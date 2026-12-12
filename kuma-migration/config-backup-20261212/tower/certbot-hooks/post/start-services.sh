#!/bin/bash
systemctl start opentakserver
systemctl start eud_handler_ssl
systemctl reload nginx
