"""The venue time zone (BR-02, NFR-07). Instants are stored in UTC and evaluated here.

Kept in the domain so business rules need no HTTP or framework import; app.core.clock
re-exports it for the API layer and the tests.
"""

from zoneinfo import ZoneInfo

BUSINESS_TZ = ZoneInfo("Asia/Ho_Chi_Minh")
