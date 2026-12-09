import asyncio
from collections import defaultdict
from contextlib import AbstractAsyncContextManager
from uuid import UUID

from app.domain.capabilities.ports import CapabilityLocks


class AsyncioCapabilityLocks(CapabilityLocks):
    def __init__(self) -> None:
        self._locks: defaultdict[UUID, asyncio.Lock] = defaultdict(asyncio.Lock)

    def lock(self, capability_id: UUID) -> AbstractAsyncContextManager[None]:
        return self._locks[capability_id]
