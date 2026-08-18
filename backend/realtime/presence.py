"""Redis-backed presence tracking (spec §6).

Keys:

- ``banter:online:{ws_id}`` — set of user ids currently online in a workspace.
- ``banter:conn:{ws_id}:{user_id}`` — open-connection counter (INCR on
  connect, DECR on disconnect) with a TTL refreshed on every ping.

Known accepted limitation: a crashed server can leave stale set entries until
the affected user reconnects; the counter TTL bounds the staleness window for
the counters themselves.
"""

import asyncio
import weakref

import redis
import redis.asyncio as aioredis
from django.conf import settings

CONNECTION_TTL_SECONDS = 300

_sync_client = None
_async_clients = weakref.WeakKeyDictionary()
_fake_server = None


def _get_fake_server():
    # ``REDIS_URL=memory://`` swaps in an in-process fakeredis server so the
    # app can run without a Redis instance (local dev / CI fallback). The
    # Docker stack keeps the real Redis backend via redis:// URLs.
    global _fake_server
    if _fake_server is None:
        import fakeredis

        _fake_server = fakeredis.FakeServer()
    return _fake_server


def _get_sync_client():
    global _sync_client
    if _sync_client is None:
        if settings.REDIS_URL.startswith("memory://"):
            import fakeredis

            _sync_client = fakeredis.FakeRedis(
                server=_get_fake_server(), decode_responses=True
            )
        else:
            _sync_client = redis.Redis.from_url(
                settings.REDIS_URL, decode_responses=True
            )
    return _sync_client


def _get_async_client():
    # One client per running event loop: redis.asyncio connections are bound
    # to the loop they were created on, and tests spin up a fresh loop per test.
    loop = asyncio.get_running_loop()
    client = _async_clients.get(loop)
    if client is None:
        if settings.REDIS_URL.startswith("memory://"):
            import fakeredis.aioredis

            client = fakeredis.aioredis.FakeRedis(
                server=_get_fake_server(), decode_responses=True
            )
        else:
            client = aioredis.Redis.from_url(
                settings.REDIS_URL, decode_responses=True
            )
        _async_clients[loop] = client
    return client


def _online_key(ws_id):
    return f"banter:online:{ws_id}"


def _conn_key(ws_id, user_id):
    return f"banter:conn:{ws_id}:{user_id}"


async def connect(ws_id, user_id):
    """Record a new connection. Returns True if the user just came online."""
    client = _get_async_client()
    conn_key = _conn_key(ws_id, user_id)
    count = await client.incr(conn_key)
    await client.expire(conn_key, CONNECTION_TTL_SECONDS)
    await client.sadd(_online_key(ws_id), user_id)
    return count == 1


async def disconnect(ws_id, user_id):
    """Record a closed connection. Returns True if the user went offline."""
    client = _get_async_client()
    conn_key = _conn_key(ws_id, user_id)
    count = await client.decr(conn_key)
    if count <= 0:
        await client.delete(conn_key)
        await client.srem(_online_key(ws_id), user_id)
        return True
    return False


async def touch(ws_id, user_id):
    """Refresh the connection TTL (called on client ping)."""
    await _get_async_client().expire(
        _conn_key(ws_id, user_id), CONNECTION_TTL_SECONDS
    )


async def online_ids(ws_id):
    """User ids currently online in the workspace."""
    members = await _get_async_client().smembers(_online_key(ws_id))
    return sorted(int(user_id) for user_id in members)


def online_ids_sync(ws_id):
    """Sync variant of ``online_ids`` for REST views/serializers."""
    members = _get_sync_client().smembers(_online_key(ws_id))
    return sorted(int(user_id) for user_id in members)
