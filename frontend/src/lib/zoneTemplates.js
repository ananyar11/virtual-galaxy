// Ready-made campus policies. Picking one fills the zone form; every value can still be edited.
const WEEKDAYS = [0, 1, 2, 3, 4, 5] // Mon-Sat
const base = { restricted: false, schedule: [], loiter_seconds: '', crowd_limit: '', vehicles_prohibited: false, unattended_seconds: '', running_limit: '', sensitivity: 'medium' }
const t = (group, name, hint, rules) => ({ group, name, hint, rules: { ...base, ...rules } })

export const ZONE_TEMPLATES = [
  // Restricted rooms
  t('Restricted rooms', 'Server / electrical room', 'No entry at any time', { restricted: true, sensitivity: 'high' }),
  t('Restricted rooms', 'Terrace / rooftop', 'No entry at any time', { restricted: true, loiter_seconds: 60 }),
  t('Restricted rooms', 'Chemistry / computer lab', 'Open Mon-Sat 8 AM-6 PM only', { restricted: true, schedule: [{ days: WEEKDAYS, start: '08:00', end: '18:00' }] }),
  t('Restricted rooms', 'Exam paper / records room', 'Office hours only, high sensitivity', { restricted: true, schedule: [{ days: [0, 1, 2, 3, 4], start: '09:00', end: '17:00' }], loiter_seconds: 60, sensitivity: 'high' }),
  t('Restricted rooms', 'Staff room', 'Working hours only', { restricted: true, schedule: [{ days: WEEKDAYS, start: '08:00', end: '18:00' }] }),
  t('Restricted rooms', 'Workshop / machine shop', 'Lab hours only, no running near machines', { restricted: true, schedule: [{ days: WEEKDAYS, start: '08:00', end: '17:00' }], running_limit: 1.8 }),
  // Hostels and gates
  t('Gates & hostels', "Girls' hostel gate", 'Loitering over 2 minutes', { loiter_seconds: 120, sensitivity: 'high' }),
  t('Gates & hostels', 'Hostel entrance after curfew', 'Entry allowed 6 AM-10 PM', { restricted: true, schedule: [{ days: [0, 1, 2, 3, 4, 5, 6], start: '06:00', end: '22:00' }] }),
  t('Gates & hostels', 'Main gate / security cabin', 'Loitering and abandoned bags', { loiter_seconds: 180, unattended_seconds: 60 }),
  t('Gates & hostels', 'Boundary wall / back fence', 'Nobody should be here', { restricted: true, loiter_seconds: 30, sensitivity: 'high' }),
  // Common areas
  t('Common areas', 'Exam hall corridor', 'Gatherings and running', { crowd_limit: 8, running_limit: 2.0 }),
  t('Common areas', 'Library / reading hall', 'Unattended bags, crowds, running', { unattended_seconds: 120, crowd_limit: 15, running_limit: 2.0 }),
  t('Common areas', 'Staircase', 'Running and crowding (stampede risk)', { running_limit: 2.2, crowd_limit: 10 }),
  t('Common areas', 'Canteen', 'Large gatherings only', { crowd_limit: 40, sensitivity: 'low' }),
  // Outdoor / vehicles
  t('Outdoor & vehicles', 'Pedestrian walkway / lawn', 'No cars or bikes; unattended bags', { vehicles_prohibited: true, unattended_seconds: 90 }),
  t('Outdoor & vehicles', 'Building entrance / fire exit', 'No vehicles; nothing left blocking it', { vehicles_prohibited: true, unattended_seconds: 30, loiter_seconds: 300 }),
  t('Outdoor & vehicles', 'Parking lot', 'Closed 10 PM-6 AM; loitering near vehicles', { restricted: true, schedule: [{ days: [0, 1, 2, 3, 4, 5, 6], start: '06:00', end: '22:00' }], loiter_seconds: 300 }),
]
