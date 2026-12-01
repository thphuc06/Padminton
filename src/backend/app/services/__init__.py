"""Service layer: business rules and transaction boundaries (PA3 Sections 4.2.3-4.2.6).

BookingService, RecruitmentService, ScheduleService, ... live here. Services depend on
Clock, PolicyParameters, the policies in `app.domain`, a RepositorySet and a UnitOfWork,
never on HTTP or SQL details, so they are unit-tested with fakes (PA4 Table 2.2).
Coverage of this package and `app.domain` is gated at 70% lines (NFR-13).
"""
