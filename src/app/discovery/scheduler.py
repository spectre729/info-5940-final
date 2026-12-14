"""One in-process four-hour timer. No work runs while the app is closed."""

import asyncio
from datetime import timedelta

from app.contracts.types import AppError, ErrorCode, Principal, ProfileId
from app.discovery.scan import Receipt, ScanCoordinator, ScanReport
from app.shortlist.ranking import utc

INTERVAL = timedelta(hours=4)


class Scheduler:
    def __init__(self, scans: ScanCoordinator, principal: Principal, profile_id: ProfileId):
        self.scans = scans
        self.principal = principal
        self.profile_id = profile_id
        self._timer: asyncio.Task | None = None
        self._next = None
        self.last_error: ErrorCode | None = None

    def start(self) -> tuple[ScanReport | None, Receipt | None]:
        """Call once from app startup. The saved report is available before new I/O."""
        if self._timer is not None:
            return self.scans.report(self.principal, self.profile_id), None
        self.scans.recover_interrupted(self.principal, self.profile_id)
        saved = self.scans.report(self.principal, self.profile_id)
        last = self.scans.last_success(self.principal, self.profile_id)
        now = utc(self.scans.clock())
        due = last is None or now - last > INTERVAL
        receipt = None
        if due and self.scans.enabled:
            receipt = self.scans.request_scan(self.principal, self.profile_id, trigger="startup")
        self._next = (now if due else last) + INTERVAL
        self._timer = asyncio.create_task(self._loop())
        return saved, receipt

    def tick(self) -> Receipt | None:
        now = utc(self.scans.clock())
        if not self._timer or now < self._next:
            return None
        receipt = None
        if self.scans.enabled:
            receipt = self.scans.request_scan(self.principal, self.profile_id, trigger="scheduled")
            self.last_error = None
        self._next = now + INTERVAL
        return receipt

    async def _loop(self) -> None:
        while True:
            await asyncio.sleep(max(0, (self._next - utc(self.scans.clock())).total_seconds()))
            try:
                self.tick()
            except AppError as error:
                self.last_error = error.code
                # A conflicting run leaves the deadline due. Avoid a busy retry loop.
                await asyncio.sleep(15)

    async def stop(self) -> None:
        if self._timer is not None:
            self._timer.cancel()
            await asyncio.gather(self._timer, return_exceptions=True)
            self._timer = None
            await self.scans.shutdown(self.principal, self.profile_id)
