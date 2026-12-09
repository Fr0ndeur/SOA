import os
import time

from service_http import log

from . import repository

SHARDS = int(os.getenv('SHARDS', '1'))
SHARD = int(os.getenv('SHARD', '0'))
REPLICA = os.getenv('REPLICA', '0') == '1'
DELAY = 0.0
HTTP_DELAY = 0.0


def handle_session(_channel, _queue, event):
    if event['user_id'] % SHARDS != SHARD:
        return

    if DELAY:
        time.sleep(DELAY)
    result = repository.project(event, emit_result=not REPLICA)
    log('reporting', 'projection', result=result, event_id=event['id'],
        trace_id=event.get('trace_id'))


def total_seconds(user_id):
    if HTTP_DELAY:
        time.sleep(HTTP_DELAY)
    return repository.total_seconds(user_id)


def set_projection_delay(seconds):
    global DELAY
    DELAY = seconds


def set_http_delay(seconds):
    global HTTP_DELAY
    HTTP_DELAY = seconds
