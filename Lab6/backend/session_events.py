import json
import os
import threading
from contextlib import contextmanager

import pika

import outbox
from service_http import log

QUEUE = os.getenv('QUEUE', 'reports')


def channel():
    c = pika.BlockingConnection(pika.URLParameters(os.getenv(
        'AMQP_URL', 'amqp://student:student@rabbitmq:5672/%2F')))
    ch = c.channel()
    ch.exchange_declare(exchange='sessions', exchange_type='fanout', durable=True)
    for name in ('results', 'session.dlq', QUEUE):
        ch.queue_declare(queue=name, durable=True)
    for queue in os.getenv('REPORT_QUEUES', QUEUE).split(','):
        ch.queue_declare(queue=queue, durable=True)
        ch.queue_bind(queue=queue, exchange='sessions')
    ch.confirm_delivery()
    return c, ch

def publish(ch, destination, body):
    ch.basic_publish(exchange='sessions' if destination == 'sessions' else '',
                     routing_key='' if destination == 'sessions' else destination,
                     body=json.dumps(body), mandatory=True,
                     properties=pika.BasicProperties(delivery_mode=2,
                         message_id=body['id'], content_type='application/json'))


def relay(stop, role):
    while not stop.is_set():
        try:
            connection, ch = channel()
            try:
                for row in outbox.pending():
                    event = json.loads(row['body'])
                    publish(ch, row['destination'], event)
                    outbox.mark_sent(row['id'])
                    log(role, 'outbox_sent', event_id=event['id'])
            finally:
                connection.close()
        except Exception as exc:
            log(role, 'relay_retry', error=str(exc))
        stop.wait(1)


def consume(stop, role, queues, handle):
    while not stop.is_set():
        try:
            connection, ch = channel()
            ch.basic_qos(prefetch_count=1)
            try:
                while not stop.is_set():
                    got = False
                    for queue in queues:
                        method, _, body = ch.basic_get(queue=queue, auto_ack=False)
                        if method is None:
                            continue
                        got = True
                        handle(ch, queue, json.loads(body))
                        ch.basic_ack(method.delivery_tag)
                    connection.process_data_events(time_limit=.1)
                    if not got:
                        stop.wait(.2)
            finally:
                connection.close()
        except Exception as exc:
            log(role, 'consumer_retry', error=str(exc))
            stop.wait(1)


@contextmanager
def run_workers(role, queues, handle):
    stop = threading.Event()
    threads = (
        threading.Thread(target=relay, args=(stop, role), daemon=True),
        threading.Thread(target=consume, args=(stop, role, queues, handle), daemon=True),
    )
    for thread in threads:
        thread.start()
    try:
        yield
    finally:
        stop.set()
        for thread in threads:
            thread.join(timeout=2)
