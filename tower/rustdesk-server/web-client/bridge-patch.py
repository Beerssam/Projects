#!/usr/bin/env python3
# bridge-patch.py -- runs INSIDE the web-client Docker build (js-build stage).
# Teaches the bundled v1 JS engine the bridge words the 1.3.2 Flutter UI
# speaks but the engine never learned:
#   getByName('options')          -- without it the Network settings pane
#                                    jsonDecode('')s and renders blank, and
#                                    the mobile ID/Relay dialog never opens
#   setByName('options', ...)     -- the pane's Apply write path
#   setByName('session_add_sync') -- Dart calls this before session_start
#   setByName('session_start')    -- without it Connect is silently ignored
#                                    (zero network traffic, endless spinner)
#   setByName('session_close')    -- alias for the engine's 'close'
# Plus the frame channel: the engine called onRgba(pixels) with ONE
# argument while Dart registered window.onRgba(display, rgba) -- every
# frame landed in the 'display' slot, 'rgba' arrived null, and Dart
# discarded every decoded frame (session connected, white screen).
# Both engine call sites now pass display 0 explicitly.
# v3 -- the picture still arrived black: every other link in the pixel
# chain checks out except the WebGL readback in globals.draw() (detached
# canvas, readPixels returns an all-zero buffer on Sam's browsers, Dart
# faithfully paints transparent black). Force the WASM worker conversion
# path instead, and fix that path's byte order: yuv420_rgb24_std writes
# B,G,R while Dart expects R,G,B (proven by executing the real yuv.wasm).
# v4 -- the exhaustive bridge census: of 66 getByName/setByName names the
# 1.3.2 Dart layer emits, 45 had no engine case at all. Every missing read
# returned '' (Display-page radios all unselected, Language list empty,
# home-page status throwing on jsonDecode('')) and every missing write
# was silently dropped (settings taps doing nothing, the peer cursor
# pushes behind Sam's "broken image mouse" discarded). v4 implements
# the whole missing vocabulary with localStorage/engine-truth semantics,
# plus shadow fixes for two shape bugs in cases that did exist (login's
# remember flag, switch_display's argument).
# v5 -- the complete re-audit (sixth investigation) proved every link
# from the server's encoder decision to the socket, and from onRgba to
# the compositor. The one segment never observed working is the
# engine's receive loop surviving to decode a real frame, and it has
# two silent killers: (1) handleVideoFrame uses _videoDecoder without
# checking it exists -- the decoder loads async, so an early frame
# throws a TypeError inside msgLoop, which has no try/catch, and the
# session's only inbound loop dies while outbound input keeps working;
# (2) websock.next() rejects after 12 s of inbound silence, with the
# same fatal result. v5 hardens connection.ts/websock.ts: guard the
# decoder handoff (drop + ack the batch, request a fresh key frame
# when the decoder lands), try/catch the per-message dispatch, and
# make the receive timeout non-fatal.
# v6 -- v5 changed nothing visible, so stop diagnosing blind (Sam's
# call): a log tap inside globals.js mirrors the page's console
# (log/error/warn), window.onerror and unhandled rejections to a
# same-origin beacon URL; the container's nginx access log records
# each line, readable on the tower with docker logs. Also marks the
# first received video batch in connection.ts, so one test session
# shows, in order: decoder loaded? frames dispatched? decode timings?
# dispatch errors? -- from the browser's own mouth.
# v7 -- the tap's first catch, proven frame-for-frame against the live
# main.dart.js stack: jsonfyForDart JSON-stringifies EVERY peer_info
# field, but platform_additions is ALREADY JSON text, so it arrives
# double-encoded; Dart decodes once and stores a String in the
# Map-typed platformAdditions field (the compiled store does no cast),
# and every platform getter (isHeadless first) then throws
# ArgumentError 'Invalid argument (index): "headless"', aborting the
# RemoteToolbar build on every rebuild. Fix: pass string fields
# through untouched -- they are already in wire form, exactly as the
# Rust FFI delivers them. (The frame path reads no platform getter,
# so this is proven for the toolbar/exception; the picture verdict
# still comes from the test, with the tap watching.)
# v8 -- v7 verified live Dec 4 (headless exception GONE from the log).
# But the same session exposed a v5 self-inflicted wound: the
# decoder-load callback's refresh() sent on a still-CONNECTING socket
# (warm cache made the decoder instant) and threw uncaught; that
# session never dispatched a frame. v8 removes the refresh call.
# Also verified in passing: v5's websock next() timeout edit is
# genuinely in the patched source; the one 'Timeout' rejection still
# seen comes from websock's connect() promise, a different site.
# v9 -- Dec 4 afternoon: the phone session WORKS end to end (picture,
# control, audio; decoder reports printing). Desktop Chrome on Sam's
# work network still dies in connect setup: that proxy passes 443 but
# strangles WebSockets on 21118/21119 (the hosted client, riding 443
# paths, connected from the same chair). So route the page's legs over
# 443: getrUriFromRs now returns wss://<host>/ws/id and /ws/relay --
# the tower nginx 443 locations from Stage 1, which proxy to
# 21118/21119 and gate nothing by origin. Both legs (rendezvous and
# relay) derive from this one function, and web sessions are always
# relayed (connection_ready direct:false), so this covers the whole
# path. Also empties testDelay's body: Sam scrapped the public-server
# probes on Dec 2, and their timeouts were the stray 'Timeout'
# unhandled rejections polluting the tap log (page-load +7s, twice
# confirmed). PORT is void-read to satisfy noUnusedLocals.
# v10 -- Dec 4 evening: the account-server build. The v4 census already
# planted the 'api_server' read (returns localStorage 'api-server',
# which the new seed patch plants as https://beershome.ddns.net), so
# the login tab finally has a backend (lejianwen/rustdesk-api on the
# tower). One Dart-side fix rides along, at Sam's request: upstream's
# web bridge stub mainClearAb() throws UnimplementedError, and
# ab_model.reset() awaits it UNGUARDED during logout (every other AB
# stub's call sites are try/caught) -- the throw wedges logout on the
# "Waiting" spinner. The token is wiped before reset() runs, and the
# web client re-pulls the address book on every load anyway, so the
# patch makes mainClearAb a no-op in flutter/lib/web/bridge.dart
# (fifth file target; the flutter stage compiles the js-build tree,
# so a Dart edit here is live in the build).
# v11 -- Dec 4 night, at Sam's request: Favorites and Recent tabs.
# Both lists are event-driven in Dart (Peers._updatePeers): the model
# updates ONLY when the engine pushes {name:'load_recent_peers' /
# 'load_fav_peers', peers:'<json array>'}. The v4 stubs returned ''
# and pushed nothing, so both tabs stayed empty forever even though
# the favorites store itself (getByName/setByName 'fav') worked. v11
# makes both cases build the peer list from the engine's own store
# (connection.ts writes {tm, info} on every connect; getPeersForDart
# orders newest first) and push the event. Favorites join the stored
# 'fav' ID list against the store, with a bare {id} entry for a
# favorite this browser has never connected to. Both lists are
# browser-local by design (they die with an Incognito window); the
# account address book is the server-side list and is unaffected.
# The engine's event channel (connection_ready, peer_info, onRgba) already
# matches the Dart side, so these five cases should complete the circuit.
# v12 -- Dec 5, at Sam's request ("build the log"): store visibility.
# v11 tested empty in Sam's browser even though every link in the
# chain audits clean (tab switch calls the load; the v11 cases emit
# the right event -- proven in a Node simulation with a realistic
# store; Dart decodes whatever it is sent; connection.ts writes the
# store on every connect). The one link never observed is the store
# itself inside Sam's browser. v12 makes the page report it: the log
# tap beacons 'store-report <load|t5|t20>: peers=[ids] fav=<json>'
# from every page (home and session pages alike), and connection.ts
# logs 'store-write: peers=[ids]' on every store write. One connect
# + one look at the tower log then shows exactly which storage
# compartment each page sees. Diagnostic only; remove once the
# favorites/recents question is settled.
# v13 -- Dec 5 morning: the v12 log settled the store question --
# the session's store-write lands in the SAME page's store (one page
# load, write at connect, peers=[182010285]). So the break is at or
# after the tab click. v13 adds one beacon line inside each v11 load
# case ('load-call <event>: pushing N peers', via the tap's console
# mirror): if the line appears when Sam clicks the tab, the call and
# the emission both happened and the loss is on the Dart side; if it
# never appears, the click never reaches the engine case.
# v14 -- Dec 5 afternoon: the v13 test (run by Muse's own browser
# through Guacamole + the tower log) PROVED the click path: tab
# clicks fire 'load-call ... pushing 0 peers' in a fresh browser.
# So the call and the emission both work. Combined with v12's proof
# that the store key lands at connect, the remaining suspect is the
# store ENTRY's shape at click time: getPeersForDart skips entries
# lacking tm or info, and the v12 log only ever printed keys. A
# later write under the same id with a fresh options object (no
# info) would leave the key in place while emptying the list. v14
# extends the recents load-call line with the raw store JSON (first
# 200 chars) so one click after a real session shows the entry's
# actual contents.
# v15 -- Dec 5, THE ROOT CAUSE, read from the Dart source: the v14
# test proved the whole engine side (store entry complete, click
# fires the case, pushEvent emits a valid event, three times). The
# event still never reaches the Peers model, because of where Dart
# listens. The peer-list handlers live in PlatformFFI._eventHandlers
# and are dispatched ONLY by PlatformFFI.tryHandle -- which the web
# PlatformFFI calls ONLY from its window.onRegisteredEvent callback
# (web_model.dart init). NO JavaScript in this engine ever calls
# onRegisteredEvent: the engine pushes everything through
# window.onGlobalEvent, which Dart binds only to per-session
# listeners (setEventCallback in updateEventListener) whose else
# branch drops unknown names -- and before the first session it is
# not bound at all, so the bare call in pushEvent throws and takes
# the event with it (the empty 'Uncaught' beacons at click+0s in
# the v14 log). In the native client the Rust core feeds tryHandle
# directly; the web port's wiring is simply broken upstream -- the
# same family of v1 drift as the bridge vocabulary. v15 makes
# pushEvent (and the msgbox helper, same bare call) deliver to BOTH
# callbacks, each guarded: session events keep their road, and
# tryHandle no-ops any name with no registered handler, so dual
# delivery is safe. This also finally routes callback_query_onlines
# to the Peers models (online dots).
import sys

PATH = sys.argv[1] if len(sys.argv) > 1 else "/src/rustdesk/flutter/web/js/src/globals.js"

src = open(PATH).read()

if "session_add_sync" in src:
    sys.exit("ERROR: globals.js already contains session_add_sync -- already patched. Aborting.")

anchor_get = """    case 'option':
      return localStorage.getItem(arg);
"""
insert_get = anchor_get + """    case 'options':
      return {
        'custom-rendezvous-server': localStorage.getItem('custom-rendezvous-server') || '',
        'relay-server': localStorage.getItem('relay-server') || '',
        'api-server': localStorage.getItem('api-server') || '',
        'key': localStorage.getItem('key') || '',
      };
"""
if src.count(anchor_get) != 1:
    sys.exit("ERROR: _getByName 'option' anchor found %d times (expected 1). Aborting." % src.count(anchor_get))
src = src.replace(anchor_get, insert_get)

anchor_set = """    case 'connect':
      newConn();
      startConn(value);
      break;
"""
insert_set = """    case 'options': {
      const opts = JSON.parse(value);
      for (const k of ['custom-rendezvous-server', 'relay-server', 'api-server', 'key']) {
        if (opts[k] !== undefined) localStorage.setItem(k, opts[k]);
      }
      break;
    }
    case 'session_add_sync':
      return '';
    case 'session_start': {
      const sid = JSON.parse(value).id;
      newConn();
      startConn(sid);
      break;
    }
    case 'session_close':
      close();
      break;
    case 'login':
      // Shadows the original case below (a switch runs the first match):
      // Dart sends remember as a JSON boolean; the original tested
      // == 'true' and never matched, so remember-me never persisted.
      value = JSON.parse(value);
      curConn.setRemember(value.remember === true || value.remember == 'true');
      curConn.login(value.password);
      break;
    case 'switch_display': {
      // Shadows the original: Dart sends JSON {value:[n]}; the engine
      // wants the bare display number.
      try { const sd = JSON.parse(value); curConn.switchDisplay(Array.isArray(sd.value) ? sd.value[0] : sd.value); }
      catch (e) { curConn.switchDisplay(value); }
      break;
    }
""" + anchor_set
if src.count(anchor_set) != 1:
    sys.exit("ERROR: setByName 'connect' anchor found %d times (expected 1). Aborting." % src.count(anchor_set))
src = src.replace(anchor_set, insert_set)

# --- frame delivery: the engine calls onRgba(pixels) with ONE argument,
# but Dart registered window.onRgba(display, rgba). The pixels landed in
# the int 'display' slot, 'rgba' arrived null, and the Dart wrapper's
# null check silently discarded every decoded frame (white session page).
for old, new in (
    ("    onRgba(flipPixels);", "    window.onRgba(0, flipPixels);"),
    ("      onRgba(e.data);", "      window.onRgba(0, e.data);"),
):
    if src.count(old) != 1:
        sys.exit("ERROR: onRgba anchor %r found %d times (expected 1). Aborting."
                 % (old, src.count(old)))
    src = src.replace(old, new)

# --- WebGL sink: never select it. Its readback of a detached canvas
# returns an all-zero buffer on the target browsers (uniformly black
# frames in a fully live session). The else branch creates the yuv.js
# WASM worker; window.init already wires its replies to onRgba.
anchor_gl = "if (YUVCanvas.WebGLFrameSink.isAvailable()) {"
if src.count(anchor_gl) != 1:
    sys.exit("ERROR: WebGL sink anchor found %d times (expected 1). Aborting." % src.count(anchor_gl))
src = src.replace(anchor_gl, "if (false) { // GL readback on a detached canvas returns zeros on target browsers; use the WASM worker path")

# --- v4 section 0: globals.js must see the generated language table
# for the 'langs' case below.
anchor_imp = 'import { checkIfRetry, version } from "./gen_js_from_hbb";'
if src.count(anchor_imp) != 1:
    sys.exit("ERROR: gen_js_from_hbb import anchor found %d times (expected 1). Aborting." % src.count(anchor_imp))
src = src.replace(anchor_imp, 'import { checkIfRetry, version, LANGS } from "./gen_js_from_hbb";')

# --- v6: the log tap. Inserted right after the imports so it is live
# before any engine code logs. Beacons go to a RELATIVE 'rdlog' URL:
# from /rustdesk/ it reaches the container as /rdlog, from the root
# test vhost as /rdlog -- either way the container's nginx access log
# records the full request line, message included (the 404 is fine).
anchor_tap = 'import { checkIfRetry, version, LANGS } from "./gen_js_from_hbb";'
insert_tap = anchor_tap + """

// --- log tap (v6): mirror console + page errors to the container's
// nginx access log via a beacon image, so a phone session's console
// can be read on the tower with docker logs rustdesk-web-client.
(function () {
  try {
    var send = function (line) {
      try {
        var img = new Image();
        img.src = 'rdlog?m=' + encodeURIComponent(String(line).slice(0, 300));
      } catch (e) {}
    };
    ['log', 'error', 'warn'].forEach(function (level) {
      var orig = console[level] ? console[level].bind(console) : function () {};
      console[level] = function () {
        try {
          var parts = [];
          for (var i = 0; i < arguments.length; i++) {
            var a = arguments[i];
            parts.push(typeof a === 'string' ? a : (a && a.message ? a.message : String(a)));
          }
          send(level + ': ' + parts.join(' '));
        } catch (e) {}
        orig.apply(null, arguments);
      };
    });
    window.addEventListener('error', function (ev) { send('window.onerror: ' + (ev.message || ev.type)); });
    window.addEventListener('unhandledrejection', function (ev) { send('unhandledrejection: ' + (ev.reason && ev.reason.message ? ev.reason.message : String(ev.reason))); });
    send('logtap: installed');
    var reportStore = function (tag) {
      try {
        var ids = [];
        try { ids = Object.keys(JSON.parse(localStorage.getItem('peers') || '{}')); } catch (e) {}
        var fav = 'unread';
        try { fav = localStorage.getItem('fav') || 'null'; } catch (e) {}
        send('store-report ' + tag + ': peers=[' + ids.join(',') + '] fav=' + fav);
      } catch (e) {}
    };
    reportStore('load');
    setTimeout(function () { reportStore('t5'); }, 5000);
    setTimeout(function () { reportStore('t20'); }, 20000);
  } catch (e) {}
})();
"""
if src.count(anchor_tap) != 1:
    sys.exit("ERROR: log tap anchor found %d times (expected 1). Aborting." % src.count(anchor_tap))
src = src.replace(anchor_tap, insert_tap)

# --- v7: jsonfyForDart must not double-encode string fields.
# platform_additions is already JSON text on the wire; stringifying it
# again makes Dart store a String where a Map belongs, and every
# platform-additions getter throws. Strings pass through as-is.
anchor_jsonfy = "    tmp[key] = value instanceof Uint8Array ? '[' + value.toString() + ']' : JSON.stringify(value);"
if "typeof value === 'string' ? value" in src:
    sys.exit("ERROR: v7 jsonfy fix already applied. Aborting.")
if src.count(anchor_jsonfy) != 1:
    sys.exit("ERROR: jsonfy anchor found %d times (expected 1). Aborting." % src.count(anchor_jsonfy))
src = src.replace(anchor_jsonfy, "    tmp[key] = value instanceof Uint8Array ? '[' + value.toString() + ']' : (typeof value === 'string' ? value : JSON.stringify(value));")

# --- v4 section 1: _getByName -- the missing read vocabulary, inserted
# before the 'image_quality' case.
anchor_get4 = """    case 'image_quality':
      return curConn.getImageQuality();
"""
insert_get4 = """    case 'option:toggle':
      // Dart 1.3.2 name for the engine's 'toggle_option'. Dart's option
      // keys are underscore-form; the engine stores them dash-form.
      return curConn ? (curConn.getOption(String(arg).replace(/_/g, '-')) || false) : false;
    case 'option:session': {
      // Session options: 'image_quality' lives on the connection; the
      // rest are read back from the store the setByName case writes,
      // falling back to the connection's own option map.
      if (arg == 'image_quality') {
        if (curConn) return curConn.getImageQuality();
        return localStorage.getItem('session:image_quality') || '';
      }
      const sget = localStorage.getItem('session:' + arg);
      if (sget !== null) return sget;
      if (curConn) {
        const cval = curConn.getOption(String(arg).replace(/_/g, '-'));
        if (cval !== undefined && cval !== null) return cval;
      }
      return '';
    }
    case 'option:user:default':
      // Display settings page (view style / scroll style / image quality
      // / codec / 'Y' bools). Plain localStorage, namespaced.
      return localStorage.getItem('userdefault:' + arg);
    case 'option:local':
      // Same flat storage the engine's 'option' case already uses.
      return localStorage.getItem(arg);
    case 'option:flutter:peer':
      return localStorage.getItem('flutter:peer:' + arg);
    case 'option:flutter:local':
      return localStorage.getItem('flutter:local:' + arg);
    case 'option:peer': {
      // Per-peer stored options (alias, ...): the peers store is the
      // engine's own per-peer map. arg is JSON {id, name}.
      try {
        const pq = JSON.parse(arg);
        const pv = (getPeers()[pq.id] || {})[pq.name];
        if (pv === undefined || pv === null) return '';
        return typeof pv === 'string' ? pv : JSON.stringify(pv);
      } catch (e) { return ''; }
    }
    case 'fav':
      return localStorage.getItem('fav') || '[]';
    case 'langs': {
      // Dart jsonDecodes this into [[code, name], ...] for the Language
      // combobox. Codes come from the generated translation table;
      // names are the languages' own names for themselves.
      const langNames = { en: 'English', de: 'Deutsch', fr: 'Français', es: 'Español', it: 'Italiano', pt: 'Português', ru: 'Русский', zh: '简体中文', tw: '繁體中文', ja: '日本語', ko: '한국어', hu: 'Magyar', nl: 'Nederlands', pl: 'Polski', uk: 'Українська', tr: 'Türkçe', cs: 'Čeština', da: 'Dansk', fi: 'Suomi', sv: 'Svenska', el: 'Ελληνικά', ar: 'العربية', fa: 'فارسی', th: 'ไทย', vi: 'Tiếng Việt', id: 'Bahasa Indonesia', bg: 'Български', sr: 'Српски', hr: 'Hrvatski', sk: 'Slovenčina', lt: 'Lietuvių', lv: 'Latviešu', et: 'Eesti', ro: 'Română' };
      try { return Object.keys(LANGS).map(k => [k, langNames[k] || k]); } catch (e) { return [['en', 'English']]; }
    }
    case 'api_server':
      return localStorage.getItem('api-server') || '';
    case 'my_id':
      // A controller-only web client has no ID of its own.
      return '';
    case 'my_name':
      return localStorage.getItem('my_name') || '';
    case 'uuid': {
      let u = localStorage.getItem('uuid');
      if (!u) {
        u = 'xxxxxxxx-xxxx-4xxx-yxxx-xxxxxxxxxxxx'.replace(/[xy]/g, c => {
          const r = Math.random() * 16 | 0;
          return (c == 'x' ? r : (r & 0x3 | 0x8)).toString(16);
        });
        localStorage.setItem('uuid', u);
      }
      return u;
    }
    case 'peer_has_password': {
      const pp = getPeers()[arg];
      return pp && pp['password'] ? 'true' : 'false';
    }
    case 'peer_exists':
      return getPeers()[arg] ? 'true' : 'false';
    case 'load_recent_peers':
      return '';
    case 'load_recent_peers_sync':
      return JSON.stringify(getPeers());
    case 'load_fav_peers':
      return '';
    case 'main_display':
      return JSON.stringify({ w: window.screen.width, h: window.screen.height, scaleFactor: window.devicePixelRatio || 1 });
    case 'get_conn_status':
      // Dart jsonDecodes this unguarded and requires an int status_num.
      return '{"status_num":1}';
    case 'is_using_public_server': {
      const hh = localStorage.getItem('custom-rendezvous-server') || localStorage.getItem('rendezvous-server') || '';
      return /(^|\\.)rustdesk\\.com$/.test(hh) ? 'true' : 'false';
    }
    case 'audit_server':
      // '' is the truth: there is no audit server; the caller only
      // checks isNotEmpty to decide whether to show the Note menu.
      return '';
    case 'alternative_codecs':
      // Engine truth: this client decodes VP9 only (connection.ts
      // loadVideoDecoder / handleVideoFrame). Keys are the lowercase
      // ones the Dart codec menu reads.
      return '{"vp8":false,"vp9":true,"av1":false,"h264":false,"h265":false}';
    case 'build_date':
      return '';
    case 'get_version_number': {
      const vp = String(arg).split('-')[0].split('.').map(x => parseInt(x) || 0);
      return String((vp[0] || 0) * 1000000 + (vp[1] || 0) * 1000 + (vp[2] || 0));
    }
    case 'screen_info':
      return '';
    case 'local_os': {
      const ua = navigator.userAgent;
      if (/Windows/i.test(ua)) return 'Windows';
      if (/Macintosh|Mac OS/i.test(ua)) return 'Mac OS';
      return 'Linux';
    }
""" + anchor_get4
if src.count(anchor_get4) != 1:
    sys.exit("ERROR: _getByName 'image_quality' anchor found %d times (expected 1). Aborting." % src.count(anchor_get4))
src = src.replace(anchor_get4, insert_get4)

# --- v4 section 2: setByName -- the missing write vocabulary, inserted
# after the 'input_os_password' case.
anchor_set4 = """    case 'input_os_password':
      curConn.inputOsPassword(value);
      break;
"""
insert_set4 = anchor_set4 + """    case 'option:toggle':
      if (curConn) curConn.toggleOption(String(value).replace(/_/g, '-'));
      break;
    case 'option:session': {
      // Store every session option for Dart readback; forward the ones
      // the engine consumes to the connection (os-username / os-password
      // / auto-login are read at login; bool options feed the login
      // OptionMessage and persist via the peers store).
      value = JSON.parse(value);
      localStorage.setItem('session:' + value.name, value.value === undefined || value.value === null ? '' : String(value.value));
      if (curConn) {
        if (value.name == 'image_quality') curConn.setImageQuality(value.value);
        else curConn.setOption(String(value.name).replace(/_/g, '-'), value.value);
      }
      break;
    }
    case 'option:user:default':
      value = JSON.parse(value);
      localStorage.setItem('userdefault:' + value.name, value.value === undefined || value.value === null ? '' : String(value.value));
      break;
    case 'option:local':
      value = JSON.parse(value);
      localStorage.setItem(value.name, value.value);
      break;
    case 'option:flutter:peer':
      value = JSON.parse(value);
      localStorage.setItem('flutter:peer:' + value.name, value.value);
      break;
    case 'option:flutter:local':
      value = JSON.parse(value);
      localStorage.setItem('flutter:local:' + value.name, value.value);
      break;
    case 'option:peer': {
      value = JSON.parse(value);
      const pall = getPeers();
      if (!pall[value.id]) pall[value.id] = {};
      if (value.value === '' || value.value === undefined) delete pall[value.id][value.name];
      else pall[value.id][value.name] = value.value;
      localStorage.setItem('peers', JSON.stringify(pall));
      break;
    }
    case 'fav':
      localStorage.setItem('fav', value);
      break;
    case 'cursor':
      // Dart's CursorManager pushes the peer cursor here (custom_cursor
      // .dart); the DOM cursor over the session is ours to set.
      if (value == 'auto') document.body.style.cursor = 'auto';
      else { try { const cc = JSON.parse(value); document.body.style.cursor = 'url(' + cc.url + ') ' + (cc.hotx || 0) + ' ' + (cc.hoty || 0) + ', auto'; } catch (e) {} }
      break;
    case 'flutter_key_event':
      // Map/translate keyboard modes only (legacy mode, the default,
      // uses 'input_key'). Best-effort onto the legacy key path.
      try { const fk = JSON.parse(value); if (curConn && fk.name) curConn.inputKey(fk.name, fk.down == 'true', false, false, false, false, false); } catch (e) {}
      break;
    case 'send_2fa':
    case 'toggle_privacy_mode':
    case 'toggle_virtual_display':
    case 'elevate_direct':
    case 'elevate_with_logon':
    case 'restart':
    case 'change_prefer_codec':
    case 'query_onlines':
    case 'enter_or_leave':
      // Deliberate no-ops: the v1 engine has no channel for these
      // (no 2FA, privacy-mode rendering, virtual displays, elevation,
      // remote restart, codec renegotiation, presence, enter/leave).
      // Named here so the drop is a decision, not an accident.
      break;
"""
if src.count(anchor_set4) != 1:
    sys.exit("ERROR: setByName 'input_os_password' anchor found %d times (expected 1). Aborting." % src.count(anchor_set4))
src = src.replace(anchor_set4, insert_set4)

# --- v11: recent + favorite peer lists. Dart's Peers model is
# event-driven (_updatePeers): it updates only when the engine pushes
# {name: <load event>, peers: '<json array string>'}. The v4 stubs
# returned '' and pushed nothing, so both tabs stayed empty forever.
# Build the lists from the engine's own peers store (connection.ts
# writes {tm, info} on every connect) and push. Peer.fromJson defaults
# every missing field, so {id + stored info} is a complete entry.
anchor_recents = """    case 'load_recent_peers':
      return '';
"""
if src.count(anchor_recents) != 1:
    sys.exit("ERROR: 'load_recent_peers' stub found %d times (expected 1). Aborting." % src.count(anchor_recents))
src = src.replace(anchor_recents, """    case 'load_recent_peers': {
      const recents = getPeersForDart().map(([pid, pinfo]) => ({ ...(pinfo || {}), id: pid }));
      console.log('load-call load_recent_peers: pushing ' + recents.length + ' peers; raw=' + (localStorage.getItem('peers') || '').slice(0, 200));
      pushEvent('load_recent_peers', { peers: JSON.stringify(recents) });
      return '';
    }
""")
anchor_favs = """    case 'load_fav_peers':
      return '';
"""
if src.count(anchor_favs) != 1:
    sys.exit("ERROR: 'load_fav_peers' stub found %d times (expected 1). Aborting." % src.count(anchor_favs))
src = src.replace(anchor_favs, """    case 'load_fav_peers': {
      let favIds = [];
      try { favIds = JSON.parse(localStorage.getItem('fav') || '[]'); } catch (e) { }
      const favPeers = getPeersForDart()
        .filter(([pid]) => favIds.includes(pid))
        .map(([pid, pinfo]) => ({ ...(pinfo || {}), id: pid }));
      for (const fid of favIds) {
        if (!favPeers.some(p => p.id === fid)) favPeers.push({ id: fid });
      }
      console.log('load-call load_fav_peers: pushing ' + favPeers.length + ' peers');
      pushEvent('load_fav_peers', { peers: JSON.stringify(favPeers) });
      return '';
    }
""")
for needle11 in ("pushEvent('load_recent_peers'", "pushEvent('load_fav_peers'"):
    if needle11 not in src:
        sys.exit("ERROR: v11 post-patch check failed, missing: %s" % needle11)

# --- v15: dual-deliver pushEvent + msgbox to onRegisteredEvent too
# (see header). Anchors are the pristine upstream function bodies.
if "onRegisteredEvent" in src:
    sys.exit("ERROR: globals.js already contains the v15 dual delivery -- already patched. Aborting.")
anchor_push = """export function pushEvent(name, payload) {
  payload = jsonfyForDart(payload);
  payload.name = name;
  onGlobalEvent(JSON.stringify(payload));
}"""
if src.count(anchor_push) != 1:
    sys.exit("ERROR: pushEvent anchor found %d times (expected 1). Aborting." % src.count(anchor_push))
src = src.replace(anchor_push, """export function pushEvent(name, payload) {
  payload = jsonfyForDart(payload);
  payload.name = name;
  const s = JSON.stringify(payload);
  // [bridge-patch v15] dual delivery: the peer-list handlers sit
  // behind Dart's tryHandle, bound to onRegisteredEvent, which this
  // engine never called; onGlobalEvent alone reaches only session
  // listeners (and does not exist before the first session, where
  // the bare call threw and killed the event). Guarded both ways;
  // tryHandle no-ops unregistered names, so this is safe.
  if (window.onGlobalEvent) window.onGlobalEvent(s);
  if (window.onRegisteredEvent) window.onRegisteredEvent(s);
}""")
anchor_msg = "  onGlobalEvent(JSON.stringify({ name: 'msgbox', type, title, text, hasRetry }));"
if src.count(anchor_msg) != 1:
    sys.exit("ERROR: msgbox anchor found %d times (expected 1). Aborting." % src.count(anchor_msg))
src = src.replace(anchor_msg, """  const s = JSON.stringify({ name: 'msgbox', type, title, text, hasRetry });
  if (window.onGlobalEvent) window.onGlobalEvent(s);
  if (window.onRegisteredEvent) window.onRegisteredEvent(s);""")

# --- v16: full-fidelity error capture. On the phone's page, every
# load_recent_peers push is followed by a window.onerror whose message
# arrives in the log as just "Uncaught " -- the interesting half never
# survives the plain-text beacon. Two reinforcements, no behavior change:
# (a) the tap gains a base64 channel: window.__rdlog64(tag, text) sends
#     the text base64-encoded (URL-safe alphabet, immune to whatever
#     ate the plain message), in two chunks; the error and
#     unhandledrejection listeners use it for message + stack.
# (b) pushEvent wraps each delivery in try/catch and reports a
#     synchronous throw through the base64 channel with the event name.
if "errtap64" in src:
    sys.exit("ERROR: globals.js already contains the v16 error tap -- already patched. Aborting.")
anchor_errtap = "window.addEventListener('error', function (ev) { send('window.onerror: ' + (ev.message || ev.type)); });"
if src.count(anchor_errtap) != 1:
    sys.exit("ERROR: error-listener anchor found %d times (expected 1). Aborting." % src.count(anchor_errtap))
src = src.replace(anchor_errtap, """window.__rdlog64 = function (tag, text) {
      try {
        var b = btoa(unescape(encodeURIComponent(String(text))));
        send('err64a ' + tag + ': ' + b.slice(0, 260));
        if (b.length > 260) send('err64b ' + tag + ': ' + b.slice(260, 520));
      } catch (e) {}
    };
    window.addEventListener('error', function (ev) { send('window.onerror: ' + (ev.message || ev.type)); try { window.__rdlog64('onerror', (ev.message || '') + ' ||STACK|| ' + (ev.error && ev.error.stack ? ev.error.stack : '')); } catch (e) {} });
    // errtap64""")
anchor_rej = "window.addEventListener('unhandledrejection', function (ev) { send('unhandledrejection: ' + (ev.reason && ev.reason.message ? ev.reason.message : String(ev.reason))); });"
if src.count(anchor_rej) != 1:
    sys.exit("ERROR: rejection-listener anchor found %d times (expected 1). Aborting." % src.count(anchor_rej))
src = src.replace(anchor_rej, anchor_rej + """
    window.addEventListener('unhandledrejection', function (ev) { try { var r = ev.reason; window.__rdlog64('rejection', (r && r.message ? r.message : String(r)) + ' ||STACK|| ' + (r && r.stack ? r.stack : '')); } catch (e) {} });""")
anchor_deliver = "  // tryHandle no-ops unregistered names, so this is safe.\n  if (window.onGlobalEvent) window.onGlobalEvent(s);\n  if (window.onRegisteredEvent) window.onRegisteredEvent(s);\n}"
if src.count(anchor_deliver) != 1:
    sys.exit("ERROR: v15 delivery anchor found %d times (expected 1). Aborting." % src.count(anchor_deliver))
src = src.replace(anchor_deliver, """  // tryHandle no-ops unregistered names, so this is safe.
  try { if (window.onGlobalEvent) window.onGlobalEvent(s); } catch (e) { try { window.__rdlog64 && window.__rdlog64('push-global ' + name, (e && e.message ? e.message : String(e)) + ' ||STACK|| ' + (e && e.stack ? e.stack : '')); } catch (e2) {} }
  try { if (window.onRegisteredEvent) window.onRegisteredEvent(s); } catch (e) { try { window.__rdlog64 && window.__rdlog64('push-reg ' + name, (e && e.message ? e.message : String(e)) + ' ||STACK|| ' + (e && e.stack ? e.stack : '')); } catch (e2) {} }
}
""")

for needle in ("case 'options':", "session_add_sync", "session_start", "session_close", "window.onRgba(0,", "if (false) { // GL readback", "option:user:default", "option:session", "case 'langs'", "alternative_codecs", "case 'cursor'", "flutter_key_event", "userdefault:", "LANGS } from", "logtap: installed", "typeof value === 'string' ? value", "onRegisteredEvent", "errtap64", "__rdlog64"):
    if needle not in src:
        sys.exit("ERROR: post-patch check failed, missing: %s" % needle)

open(PATH, "w").write(src)
print("bridge patch applied to globals.js: getByName/setByName now speak options/session_*")

# --- yuv.js (the WASM worker the forced path uses): its converter writes
# B,G,R order; Dart expects R,G,B. Swap the outer bytes of each pixel in
# the output buffer before it is returned to globals.js.
YUV_PATH = sys.argv[2] if len(sys.argv) > 2 else "/src/rustdesk/flutter/web/yuv.js"
yuv = open(YUV_PATH).read()
if "writes B,G,R order" in yuv:
    sys.exit("ERROR: yuv.js already contains the BGR fix -- already patched. Aborting.")
anchor_yuv = "  var out = HEAPU8.slice(outPtr, outPtr + n);"
if yuv.count(anchor_yuv) != 1:
    sys.exit("ERROR: yuv.js anchor found %d times (expected 1). Aborting." % yuv.count(anchor_yuv))
yuv = yuv.replace(anchor_yuv, anchor_yuv + """
  // yuv420_rgb24_std writes B,G,R order; the Dart side expects R,G,B.
  for (let i = 0; i < out.length; i += 4) { var tb = out[i]; out[i] = out[i + 2]; out[i + 2] = tb; }""")
open(YUV_PATH, "w").write(yuv)
print("bridge patch applied to yuv.js: BGR output swapped to RGB")

# --- v5: connection.ts -- harden the receive loop and the decoder
# handoff (see header). All anchors verified unique against the pinned
# upstream file.
CONN_PATH = sys.argv[3] if len(sys.argv) > 3 else "/src/rustdesk/flutter/web/js/src/connection.ts"
conn = open(CONN_PATH).read()
if "msgLoop dispatch error" in conn:
    sys.exit("ERROR: connection.ts already contains the v5 hardening -- already patched. Aborting.")

# (a) msgLoop: open a try around the per-message dispatch.
anchor_loop_head = """  async msgLoop() {
    while (true) {
      const msg = (await this._ws?.next()) as message.Message;
"""
if conn.count(anchor_loop_head) != 1:
    sys.exit("ERROR: msgLoop head anchor found %d times (expected 1). Aborting." % conn.count(anchor_loop_head))
conn = conn.replace(anchor_loop_head, anchor_loop_head + "      try {\n")

# (b) msgLoop: close the try with a log-and-continue catch at the end
# of the dispatch chain.
anchor_loop_tail = """      } else if (msg?.audio_frame) {
        globals.playAudio(msg?.audio_frame.data);
      }
    }
  }
"""
if conn.count(anchor_loop_tail) != 1:
    sys.exit("ERROR: msgLoop tail anchor found %d times (expected 1). Aborting." % conn.count(anchor_loop_tail))
conn = conn.replace(anchor_loop_tail, """      } else if (msg?.audio_frame) {
        globals.playAudio(msg?.audio_frame.data);
      }
      } catch (e) {
        // One bad message must not end the session: the dispatch runs
        // inside the receive loop, and an uncaught throw here used to
        // kill it silently (input kept working, picture never came).
        console.error("msgLoop dispatch error, continuing:", e);
      }
    }
  }
""")

# (c) handleVideoFrame: the decoder loads async; an early frame batch
# used to throw on dec.processFrame and take the loop with it. Drop
# and ack the batch instead.
anchor_hvf = """    if (vf.vp9s) {
      const dec = this._videoDecoder;
"""
if conn.count(anchor_hvf) != 1:
    sys.exit("ERROR: handleVideoFrame anchor found %d times (expected 1). Aborting." % conn.count(anchor_hvf))
conn = conn.replace(anchor_hvf, anchor_hvf + """      if (!dec) {
        // Decoder still loading: ack the batch and drop it. A fresh
        // dropped batches self-heal at the next key frame.
        this.sendVideoReceived();
        return;
      }
""")

# (d) When the decoder does land, request a fresh key frame so the
# stream resyncs into a live decoder even if early batches were dropped.
anchor_ld = """      this._videoDecoder = decoder;
      console.log("vp9 loaded");
"""
if conn.count(anchor_ld) != 1:
    sys.exit("ERROR: loadVideoDecoder anchor found %d times (expected 1). Aborting." % conn.count(anchor_ld))
# v8: v5 added a this.refresh() call here; the Dec 4 12:33 live log
# caught it firing from the decoder-load callback BEFORE the socket
# finished connecting (warm decoder cache) -- 'Failed to execute
# send on WebSocket: Still in CONNECTING state', uncaught, and that
# session never dispatched a frame. The refresh was speculative
# insurance; the server sends a key frame at login regardless, so the
# call is REMOVED, not replaced. The anchor is still asserted so a
# changed upstream callback fails loudly instead of passing silently.
pass  # anchor asserted above; no edit at this site anymore

# (e) v6: mark the first received video batch in the console (the log
# tap mirrors it to the tower), so a test session proves whether frame
# batches are dispatched at all.
anchor_ff = """    if (!this._firstFrame) {
      this.msgbox("", "", "");
      this._firstFrame = true;
    }
"""
if conn.count(anchor_ff) != 1:
    sys.exit("ERROR: first-frame anchor found %d times (expected 1). Aborting." % conn.count(anchor_ff))
conn = conn.replace(anchor_ff, """    if (!this._firstFrame) {
      this.msgbox("", "", "");
      this._firstFrame = true;
      console.log("videoframe-first: first video batch dispatched");
    }
""")

# (f) v9: route both WebSocket legs over the 443 path doors. Every
# session URI (rendezvous via getDefaultUri, relay via connectRelay)
# is built by getrUriFromRs; make it return the nginx /ws paths
# instead of the numbered ports, which corporate proxies strangle.
anchor_uri = """function getrUriFromRs(
  uri: string,
  isRelay: Boolean = false,
  roffset: number = 0
): string {
  if (uri.indexOf(":") > 0) {
    const tmp = uri.split(":");
    const port = parseInt(tmp[1]);
    uri = tmp[0] + ":" + (port + (isRelay ? roffset || 3 : 2));
  } else {
    uri += ":" + (PORT + (isRelay ? 3 : 2));
  }
  return SCHEMA + uri;
}
"""
if "/ws/relay" in conn:
    sys.exit("ERROR: v9 443-routing already applied. Aborting.")
if conn.count(anchor_uri) != 1:
    sys.exit("ERROR: getrUriFromRs anchor found %d times (expected 1). Aborting." % conn.count(anchor_uri))
conn = conn.replace(anchor_uri, """function getrUriFromRs(
  uri: string,
  isRelay: Boolean = false,
  roffset: number = 0
): string {
  // Route both legs over the 443 path doors (tower nginx /ws/id and
  // /ws/relay, proxied to hbbs/hbbr) instead of the numbered ports:
  // proxies that strangle WebSockets on 21118/21119 pass 443.
  void PORT;
  void roffset;
  const host = uri.split(":")[0];
  return SCHEMA + host + (isRelay ? "/ws/relay" : "/ws/id");
}
""")

# (g) v9: empty testDelay's body (Sam scrapped the public-server
# probes Dec 2; their timeouts were the stray 'Timeout' unhandled
# rejections in the tap log). Declaration and call site stay, so no
# unused-symbol error.
anchor_td = """function testDelay() {
  var nearest = "";
  HOSTS.forEach((host) => {
    const now = new Date().getTime();
    new Websock(getrUriFromRs(host), true).open().then(() => {
      console.log("latency of " + host + ": " + (new Date().getTime() - now));
      if (!nearest) {
        HOST = host;
        localStorage.setItem("rendezvous-server", host);
      }
    });
  });
}
"""
if "probes neutralized" in conn:
    sys.exit("ERROR: v9 testDelay edit already applied. Aborting.")
if conn.count(anchor_td) != 1:
    sys.exit("ERROR: testDelay anchor found %d times (expected 1). Aborting." % conn.count(anchor_td))
conn = conn.replace(anchor_td, """function testDelay() {
  // Public-server latency probes neutralized (Sam's call, Dec 2):
  // no value on a page with a baked-in server, and their timeouts
  // surfaced as unhandled rejections in the session log.
}
""")

# --- v12: log every peers-store write, so the tower log shows the
# write landing (and in which page) the moment a session connects.
if "store-write: peers=[" in conn:
    sys.exit("ERROR: connection.ts already contains the v12 store-write log -- already patched. Aborting.")
anchor_sw = '    localStorage.setItem("peers", JSON.stringify(peers));'
if conn.count(anchor_sw) != 1:
    sys.exit("ERROR: store-write anchor found %d times (expected 1). Aborting." % conn.count(anchor_sw))
conn = conn.replace(anchor_sw, anchor_sw + '\n    console.log("store-write: peers=[" + Object.keys(peers).join(",") + "]");')

for needle in ("msgLoop dispatch error", "Decoder still loading", "videoframe-first", "/ws/relay", "probes neutralized", "store-write: peers=["):
    if needle not in conn:
        sys.exit("ERROR: post-patch check failed on connection.ts, missing: %s" % needle)
open(CONN_PATH, "w").write(conn)
print("bridge patch applied to connection.ts: receive loop hardened, decoder handoff guarded")

# --- v5: websock.ts -- the 12 s receive timeout must not reject; a
# rejection used to kill msgLoop after any quiet stretch. Keep waiting
# (the socket's close event is the real end-of-session signal).
WS_PATH = sys.argv[4] if len(sys.argv) > 4 else "/src/rustdesk/flutter/web/js/src/websock.ts"
ws = open(WS_PATH).read()
if "Idle line, not a dead one" in ws:
    sys.exit("ERROR: websock.ts already contains the v5 timeout fix -- already patched. Aborting.")
anchor_ws = """        if (new Date().getTime() > tm0 + timeout) {
          reject("Timeout");
        } else {
"""
if ws.count(anchor_ws) != 1:
    sys.exit("ERROR: websock timeout anchor found %d times (expected 1). Aborting." % ws.count(anchor_ws))
ws = ws.replace(anchor_ws, """        if (new Date().getTime() > tm0 + timeout) {
          // Idle line, not a dead one: keep waiting for the next
          // message instead of rejecting. The native client has no
          // receive timeout; the rejection used to kill the session's
          // receive loop after 12 quiet seconds.
          tm0 = new Date().getTime();
          setTimeout(() => func(resolve, reject, tm0), 1);
        } else {
""")
open(WS_PATH, "w").write(ws)
print("bridge patch applied to websock.ts: receive timeout no longer fatal")

# --- v10: flutter/lib/web/bridge.dart -- mainClearAb must not throw.
# Upstream's web stub throws UnimplementedError; ab_model.reset()
# awaits it unguarded during logout, wedging the "Waiting" spinner.
# The login token is wiped before reset() runs and the web client
# re-pulls the address book from the account server on every load,
# so clearing the (unimplemented) local cache is correctly a no-op.
DART_PATH = sys.argv[5] if len(sys.argv) > 5 else "/src/rustdesk/flutter/lib/web/bridge.dart"
dart = open(DART_PATH).read()
if "logout wedges" in dart:
    sys.exit("ERROR: bridge.dart already contains the v10 mainClearAb fix -- already patched. Aborting.")
anchor_dart = """  Future<void> mainClearAb({dynamic hint}) {
    throw UnimplementedError();
  }
"""
if dart.count(anchor_dart) != 1:
    sys.exit("ERROR: bridge.dart mainClearAb anchor found %d times (expected 1). Aborting." % dart.count(anchor_dart))
replacement_dart = """  Future<void> mainClearAb({dynamic hint}) async {
    // Web bridge patch (bridge-patch v10): no local address-book
    // cache exists on web -- the book is re-pulled from the account
    // server on every load -- so clearing it is a no-op. Upstream
    // throws UnimplementedError here and ab_model.reset() awaits the
    // call unguarded, so logout wedges on the "Waiting" spinner.
  }
"""
dart = dart.replace(anchor_dart, replacement_dart)
if replacement_dart not in dart:
    sys.exit("ERROR: bridge.dart mainClearAb replacement missing after patch. Aborting.")
open(DART_PATH, "w").write(dart)
print("bridge patch applied to bridge.dart: mainClearAb is a no-op (logout fix)")
