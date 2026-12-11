with counts as (
    select
        district_id,
        school_id,
        attendance_date,
        count(*) as expected_student_days,
        count(*) filter (where attendance_status != 'unknown') as known_student_days,
        count(*) filter (where attendance_status = 'unknown') as unknown_student_days,
        count(*) filter (where attendance_status = 'absent') as absences
    from {{ ref('student_attendance') }}
    group by district_id, school_id, attendance_date
)

select
    calendar.district_id,
    calendar.school_id,
    calendar.calendar_date as attendance_date,
    coalesce(delivery.delivery_status, 'missing') as delivery_status,
    coalesce(counts.expected_student_days, 0) as expected_student_days,
    coalesce(counts.known_student_days, 0) as known_student_days,
    coalesce(counts.unknown_student_days, 0) as unknown_student_days,
    case when counts.known_student_days > 0 then counts.absences end as known_absences,
    case when counts.known_student_days = counts.expected_student_days
        then (counts.known_student_days - counts.absences) / nullif(counts.expected_student_days, 0)
    end as attendance_rate
from {{ source('attendance_inputs', 'school_calendar') }} as calendar
left join counts
    on calendar.district_id = counts.district_id
    and calendar.school_id = counts.school_id
    and calendar.calendar_date = counts.attendance_date
left join {{ source('attendance_inputs', 'deliveries') }} as delivery
    on calendar.district_id = delivery.district_id
    and calendar.school_id = delivery.school_id
    and calendar.calendar_date = delivery.attendance_date
where calendar.is_instructional_day
