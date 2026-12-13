# Reminder API assessment

The [upstream controller](https://github.com/hargata/lubelog/blob/b515838bf084d5c26a759b1d33ed476df6d93db8/Controllers/API/ReminderController.cs)
returns current reminders for a vehicle. The bot requests only
`GET /api/vehicle/reminders` with the permitted vehicle ID. It uses the
configured metric, target date, odometer and remaining distance. For a
non-ISO date it uses the server's days remaining, avoiding ambiguous dates.

A [recurring reminder](https://docs.lubelogger.com/Records/Reminders/) can
move automatically or after a manual refresh. The [webhook payload](https://github.com/hargata/lubelog/blob/b515838bf084d5c26a759b1d33ed476df6d93db8/Models/Shared/WebHookPayload.cs)
does not establish that the matching maintenance was performed. The bot
does not infer completion from an absent or rescheduled reminder. Confirm
work and manage recurring schedules in LubeLogger.
