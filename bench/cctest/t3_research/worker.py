from config import RETRY_LIMIT, TIMEOUT_SECONDS
import queue_client

def run(job):
    for attempt in range(RETRY_LIMIT):
        if queue_client.send(job, timeout=TIMEOUT_SECONDS):
            return attempt
    raise RuntimeError("gave up")
