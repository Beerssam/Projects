<?php
// SuperMon rotating banner data proxy - 2026-11-28. Fail open: a bad source -> null for that slide.
error_reporting(0);
header('Content-Type: application/json');
$cache = '/tmp/supermon-rotator-cache.json';
if (file_exists($cache) && time() - filemtime($cache) < 60) { readfile($cache); exit; }
function getj($url, $t) {
  $ua = 'KF0RIZ-SuperMon';
  if (function_exists('curl_init')) {
    $c = curl_init($url);
    curl_setopt_array($c, array(CURLOPT_RETURNTRANSFER => true, CURLOPT_TIMEOUT => $t, CURLOPT_CONNECTTIMEOUT => $t, CURLOPT_USERAGENT => $ua, CURLOPT_FOLLOWLOCATION => true));
    $b = curl_exec($c); $code = (int)curl_getinfo($c, CURLINFO_HTTP_CODE); curl_close($c);
    if ($b === false || $code < 200 || $code >= 300) return null;
    $d = json_decode($b, true); return is_array($d) ? $d : null;
}
    $ctx = stream_context_create(array('http' => array('timeout' => $t, 'ignore_errors' => true, 'header' => "User-Agent: $ua\r\n")));
    $b = @file_get_contents($url, false, $ctx);
    if ($b === false) return null;
    $d = json_decode($b, true); return is_array($d) ? $d : null;
}
$hub = 'http://192.168.1.200:62573';
$ai = getj("$hub/api/ai_status", 4);
$pool = getj("$hub/api/pool", 4);
$solar = getj("$hub/api/solar", 4);
$air = getj("$hub/api/aircraft", 4);
$conn = getj("$hub/api/connections", 4);
$kuma = getj('http://100.67.188.43:3001/api/status-page/beerspi3', 8);
$nws = getj('https://api.weather.gov/gridpoints/EAX/37,46/forecast', 5);
$aiOut = null;
if ($ai) {
  $rung = null;
  if ($pool && isset($pool['cascade'])) foreach ($pool['cascade'] as $r) if (!empty($r['current'])) { $rung = array('model' => $r['model'], 'left' => $r['left'], 'used' => $r['used'], 'cap' => $r['cap']); break; }
  $aiOut = array('status' => $ai['status'], 'last_reply' => $ai['last_reply'], 'last_keyup' => $ai['last_keyup'], 'started' => $ai['started'], 'rung' => $rung);
}
$solOut = null;
if ($solar) {
  $best = null;
  if (isset($solar['hf'])) {
    foreach ($solar['hf'] as $band => $v) if (($v['day'] ?? '') === 'Good') { $best = "$band day {$v['day']} / night {$v['night']}"; break; }
    if (!$best) foreach ($solar['hf'] as $band => $v) if (($v['day'] ?? '') === 'Fair') { $best = "$band day {$v['day']} / night {$v['night']}"; break; }
  }
  $solOut = array('sfi' => $solar['solarflux'], 'a' => $solar['aindex'], 'k' => $solar['kindex'], 'sunspots' => $solar['sunspots'], 'wind' => $solar['solarwind'], 'geomag' => $solar['geomagfield'], 'noise' => $solar['signalnoise'], 'best_hf' => $best, 'updated' => $solar['updated']);
}
$airOut = null;
if ($air && isset($air['aircraft'])) {
  $n = 0; $near = null;
  foreach ($air['aircraft'] as $a) { $n++; if (!isset($a['dst'])) continue; if ($near === null || $a['dst'] < $near['dst']) $near = $a; }
  $airOut = array('count' => $n, 'nearest' => $near ? array('callsign' => $near['callsign'], 'type' => $near['type'], 'dst' => $near['dst'], 'alt' => $near['alt']) : null);
}
$hb = getj('http://100.67.188.43:3001/api/status-page/heartbeat/beerspi3', 8);
$flOut = null;
if ($kuma && isset($kuma['publicGroupList'])) {
  $tot = 0; $up = 0; $down = array(); $unknown = 0;
  $hbl = ($hb && isset($hb['heartbeatList'])) ? $hb['heartbeatList'] : array();
  foreach ($kuma['publicGroupList'] as $g) {
    if (!isset($g['monitorList'])) continue;
    foreach ($g['monitorList'] as $m) {
      $tot++;
      $st = null;
      if (isset($m['status'])) $st = (int)$m['status'];
      else {
        $id = (string)$m['id'];
        if (isset($hbl[$id]) && is_array($hbl[$id]) && count($hbl[$id]) > 0) {
          $last = $hbl[$id][count($hbl[$id]) - 1];
          if (isset($last['status'])) $st = (int)$last['status'];
        }
      }
      if ($st === 1) $up++;
      elseif ($st === 0) $down[] = $m['name'];
      else $unknown++;
    }
  }
  $flOut = ($tot > 0) ? array('up' => $up, 'total' => $tot, 'unknown' => $unknown, 'down' => $down) : null;
}
$wxOut = null;
if ($nws && isset($nws['properties']['periods'])) {
  $p = $nws['properties']['periods'];
  $wxOut = array('now' => array('name' => $p[0]['name'], 'temp' => $p[0]['temperature'], 'short' => $p[0]['shortForecast']), 'next' => isset($p[1]) ? array('name' => $p[1]['name'], 'temp' => $p[1]['temperature'], 'short' => $p[1]['shortForecast']) : null);
}
// Node connections via AMI (rpt nodes 625730)
function amiRead($fp, $aid, $dl) {
  $out = ''; $seen = false;
  while (time() < $dl) {
    $ln = @fgets($fp);
    if ($ln === false) { $meta = stream_get_meta_data($fp); if (!empty($meta['timed_out'])) break; if (feof($fp)) break; continue; }
    if (!$seen) { if (trim($ln) === "ActionID: $aid") $seen = true; continue; }
    if ($ln === "\r\n") break;
    $out .= $ln;
  }
  return $out;
}
$nodeOut = null;
$cfg = @parse_ini_file(__DIR__ . '/allmon.ini', true);
if (isset($cfg['__REDACTED__']['__REDACTED__'], $cfg['__REDACTED__']['__REDACTED__'], $cfg['__REDACTED__']['__REDACTED__'])) {
  require_once __DIR__ . '/amifunctions.inc';
  $fp = @AMIconnect($cfg['625730']['host']);
  if ($fp) {
    @stream_set_timeout($fp, 4);
    if (@AMIlogin($fp, $cfg['__REDACTED__']['__REDACTED__'], $cfg['__REDACTED__']['__REDACTED__'])) {
      $aid = 'rot' . mt_rand();
      if (@fwrite($fp, "ACTION: COMMAND\r\nCOMMAND: rpt nodes 625730\r\nActionID: $aid\r\n\r\n") > 0) {
        $list = array();
        foreach (explode("\r\n", (string)amiRead($fp, $aid, time() + 4)) as $ln) if (preg_match('/^[A-Z]?(\d{4,})$/', trim($ln), $m)) $list[] = $m[1];
        $nodeOut = array('count' => count($list), 'nodes' => $list, 'source' => 'ami');
    }
    @fclose($fp);
  }
}
}
if (($nodeOut === null || $nodeOut["count"] === 0) && $conn && isset($conn["nodes"])) $nodeOut = array('count' => count($conn['nodes']), 'nodes' => $conn['nodes'], 'source' => 'hub');
$out = array("generated" => gmdate("c"), "nodes" => $nodeOut, "ai" => $aiOut, "fleet" => $flOut, "solar" => $solOut, "aircraft" => $airOut, "weather" => $wxOut);
$json = json_encode($out);
@file_put_contents($cache, $json, LOCK_EX);
echo $json;
