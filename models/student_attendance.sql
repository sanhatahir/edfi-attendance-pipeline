select
    calendar.district_id,
    calendar.school_id,
    calendar.calendar_date as attendance_date,
    enrollment.student_id,
    case
        when delivery.delivery_status is distinct from 'confirmed' then 'unknown'
        when event.descriptor = 'uri://ed-fi.org/AttendanceEventCategoryDescriptor#Unexcused Absence' then 'absent'
        when event.descriptor in (
            'uri://ed-fi.org/AttendanceEventCategoryDescriptor#In Attendance',
            'uri://ed-fi.org/AttendanceEventCategoryDescriptor#Tardy'
        ) then 'present'
        else 'unknown'
    end as attendance_status
from {{ source('attendance_inputs', 'school_calendar') }} as calendar
join {{ source('attendance_inputs', 'enrollments') }} as enrollment
    on calendar.district_id = enrollment.district_id
    and calendar.school_id = enrollment.school_id
    and calendar.calendar_date >= enrollment.enrollment_start_date
    and (enrollment.enrollment_end_date is null or calendar.calendar_date <= enrollment.enrollment_end_date)
left join {{ source('attendance_inputs', 'deliveries') }} as delivery
    on calendar.district_id = delivery.district_id
    and calendar.school_id = delivery.school_id
    and calendar.calendar_date = delivery.attendance_date
left join {{ source('attendance_inputs', 'attendance_events') }} as event
    on calendar.district_id = event.district_id
    and calendar.school_id = event.school_id
    and calendar.calendar_date = event.attendance_date
    and enrollment.student_id = event.student_id
where calendar.is_instructional_day
