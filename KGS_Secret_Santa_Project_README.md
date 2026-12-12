# KGS Secret Santa 2026

**Organization:** Kaizentrix Global Solutions Pvt. Ltd.  
**Project Type:** Internal employee Christmas celebration platform  
**Purpose:** Allow KGS employees to register for a Secret Santa event, automatically receive a randomly assigned partner, and privately discover their assigned person. Admins can manage participants, review assignments, edit partner allocations, and send individual email notifications.

---

## 1. Project Overview

KGS Secret Santa is a web application for managing the company's annual Secret Santa gift exchange.

The application has three main areas:

1. **Public website** – Christmas event information, instructions, and links to register or log in.
2. **Employee portal** – Employee registration, login, profile, wishlist, and private Secret Santa reveal.
3. **Admin portal** – Event management, employee management, automatic partner generation, manual partner editing, assignment validation, and email notifications.

The key workflow is:

**Register employees → Close registration → Generate random partners → Review and edit assignments → Validate → Finalize → Send individual emails → Reveal partners in employee dashboards.**

---

## 2. Goals

- Make Secret Santa registration simple for employees.
- Allow admins to manage the participant list.
- Automatically create a fair, random, one-to-one Secret Santa assignment.
- Prevent employees from being assigned to themselves.
- Prevent multiple employees from being assigned the same recipient.
- Allow admins to edit or change partner assignments before finalization.
- Keep each employee's assignment private.
- Send each employee an individual email with their assigned recipient.
- Keep an audit history of administrative changes.

---

## 3. User Roles

### 3.1 Employee

Employees can:

- Register using approved company details.
- Verify their company email address.
- Log in and securely log out.
- View and update permitted profile details.
- Add optional gift preferences or a wishlist.
- View registration and assignment status.
- Reveal their own Secret Santa recipient after assignments are finalized.
- View event instructions, date, time, and venue.

Employees must **not** be able to view the complete assignment list or another employee's assignment.

### 3.2 Admin

Admins can:

- Log in through a protected admin area.
- Create and manage Secret Santa events.
- Set registration deadlines and event details.
- Add employees manually.
- View, search, filter, edit, activate, or deactivate employee records.
- Export participant data to Excel/CSV.
- Close registration.
- Generate random Secret Santa assignments.
- Review the complete assignment table.
- Edit or change an employee's assigned recipient.
- Validate and save changes.
- Finalize and lock the draw.
- Send individual notification emails.
- View email delivery status and retry failed emails.
- View assignment change history.

Use role-based access control so employee accounts cannot access admin functions.

---

## 4. Public Website

### Suggested navigation

- Home
- About Secret Santa
- How It Works
- Event Details
- Employee Login
- Employee Registration

### Home page content

**KGS SECRET SANTA 2026**  
*Share the Joy. Surprise Someone. Celebrate Together!*

The home page should include:

- KGS branding and company logo.
- Christmas-themed hero section.
- Short introduction to the event.
- How Secret Santa works.
- Registration instructions.
- Registration deadline.
- Gift exchange date, time, and venue.
- Christmas countdown.
- Contact details for event coordinators.

Use a responsive design that works on desktop, tablet, and mobile.

---

## 5. Employee Portal

### 5.1 Registration

Suggested fields:

| Field | Description |
|---|---|
| Employee ID | Unique KGS employee identifier |
| Full Name | Employee's name |
| Company Email | Approved company email address |
| Phone Number | Contact number |
| Department | Employee department |
| Designation | Employee designation |
| Password | Secure login password |
| Confirm Password | Password confirmation |

Optional fields:

- Gift preferences
- Wishlist
- Gift restrictions or useful notes

Registration requirements:

- Validate required fields.
- Prevent duplicate employee IDs and email addresses.
- Verify the email address using an OTP or verification link.
- Permit registration only for approved employees, using an employee allowlist or admin approval.
- Hash passwords securely; never store plain-text passwords.

### 5.2 Login

- Company email and password.
- Forgot-password flow.
- Secure session handling.
- Logout.

### 5.3 Employee dashboard

Display:

- Welcome message and employee name.
- Profile information.
- Registration status.
- Secret Santa assignment status.
- Event details and instructions.
- Wishlist or gift preferences.
- A private **My Secret Santa** section.

### 5.4 Secret Santa reveal

Before finalization, show a waiting state such as:

> Your Secret Santa partner will be revealed once the event admin finalizes the draw.

After finalization, show:

- Assigned recipient's name.
- Optional recipient department, if approved by the event admin.
- Recipient's optional wishlist or gift preferences.
- A festive reveal animation.

Only the logged-in employee's own recipient should be returned by the backend.

---

## 6. Admin Portal

### 6.1 Admin dashboard

Show useful statistics:

- Total eligible employees.
- Registered participants.
- Pending registrations.
- Total confirmed participants.
- Assignment status.
- Emails sent.
- Emails pending or failed.

### 6.2 Employee management

Provide:

- Employee list with pagination.
- Search by name, employee ID, or email.
- Department filters.
- Add employee.
- Edit employee details.
- Activate/deactivate employee.
- Remove or withdraw an employee, subject to event state.
- Export participant information.

### 6.3 Event management

Admins should be able to:

- Create a new event.
- Set event name and year.
- Set registration opening and closing dates.
- Set gift exchange date, time, and venue.
- Add event instructions and gift budget guidance.
- Open or close registration.
- View the event's current status.

Suggested event statuses:

`Draft → Registration Open → Registration Closed → Draw Generated → Finalized → Completed`

---

## 7. Automatic Random Secret Santa Assignment

This is the core feature.

When registration closes, the admin selects **Generate Random Partners**.

The system should:

1. Retrieve the eligible participants for the selected event.
2. Confirm that there are enough participants (at least two).
3. Generate a random one-to-one assignment.
4. Ensure nobody is assigned to themselves.
5. Ensure every participant gives to exactly one person.
6. Ensure every participant receives from exactly one person.
7. Save the generated assignments as a draft.
8. Show the admin the complete assignment table for review.

### Example: Five employees

Participants:

- Employee 1
- Employee 2
- Employee 3
- Employee 4
- Employee 5

Example valid random assignment:

| Secret Santa giver | Assigned recipient |
|---|---|
| Employee 1 | Employee 3 |
| Employee 2 | Employee 5 |
| Employee 3 | Employee 4 |
| Employee 4 | Employee 2 |
| Employee 5 | Employee 1 |

This is only an example. The application must generate a fresh randomized result for the actual participant list.

### Random number display

The admin may optionally see a unique random sequence number for each participant as a draw reference. The number is separate from the partner assignment.

For example, if there are five participants, the system can display a shuffled sequence containing 1, 2, 3, 4, and 5 exactly once. Do not use a simple random-number selection that can create duplicate numbers or self-assignments.

### Assignment algorithm requirements

Use a proper derangement or randomized cycle-based matching algorithm. A simple safe approach is:

- Randomly shuffle the participant list.
- Assign each participant to the next participant in the shuffled list.
- Assign the last participant to the first participant.

This creates a one-to-one assignment with no self-assignment when there are at least two distinct participants.

The system should use a cryptographically secure random shuffle where practical. Store the generated draft and its version so that refreshes do not silently generate a different draw.

---

## 8. Admin Edit / Change Partner Feature

After automatic generation, the admin must be able to edit or change any Secret Santa partner **before finalization**.

### Assignment management table

| Employee | Automatically assigned partner | Admin action |
|---|---|---|
| Employee 1 | Employee 3 | Edit |
| Employee 2 | Employee 5 | Edit |
| Employee 3 | Employee 4 | Edit |
| Employee 4 | Employee 2 | Edit |
| Employee 5 | Employee 1 | Edit |

### Edit interaction

When the admin selects **Edit**:

1. Open an edit dialog.
2. Display the giver's name.
3. Display the current assigned recipient.
4. Show a dropdown of eligible recipients.
5. Exclude the giver from the selectable list.
6. Let the admin choose a new recipient.
7. Validate the complete assignment set.
8. Show a clear preview of any other assignment affected by the change.
9. Require confirmation.
10. Save the change and record who changed it and when.

### Recommended edit behavior: swap partners

For a one-to-one assignment, changing one recipient should normally perform a swap.

Example before edit:

| Giver | Recipient |
|---|---|
| Employee 1 | Employee 3 |
| Employee 2 | Employee 5 |
| Employee 3 | Employee 4 |
| Employee 4 | Employee 2 |
| Employee 5 | Employee 1 |

If the admin changes Employee 1's recipient from Employee 3 to Employee 4, the system can swap the affected assignments:

| Giver | Recipient |
|---|---|
| Employee 1 | Employee 4 |
| Employee 2 | Employee 5 |
| Employee 3 | Employee 3 |

The example above is **invalid** because Employee 3 would receive themselves. Therefore, the application must not save a naive swap if it creates a self-assignment. It should instead find a valid reassignment or ask the admin to make a different selection.

The final validation must always guarantee:

- No self-assignment.
- No duplicate recipient.
- Every giver has exactly one recipient.
- Every recipient is assigned exactly once.
- All participants are included.

If a valid arrangement cannot be produced for the requested change, show an explanation and do not save it.

### Other admin controls

- Regenerate all draft assignments before finalization.
- Edit individual partner assignments.
- Cancel an edit.
- Preview all assignments.
- Save draft changes.
- Finalize and lock assignments.

Every regeneration or edit should be recorded in an audit log. Do not silently overwrite finalized assignments.

---

## 9. Finalization

Before finalization, show a confirmation summary:

- Number of eligible participants.
- Number of assignments.
- Self-assignment validation.
- Duplicate-recipient validation.
- Missing-assignment validation.
- Email address validation.

The admin must explicitly confirm **Finalize Assignments**.

After finalization:

- Lock the draw.
- Prevent normal regeneration or editing.
- Make assignments visible to employees in their own dashboards.
- Enable the email notification process.

Any post-finalization correction must use a separate controlled reassignment process, record the reason, preserve history, and notify affected employees appropriately.

---

## 10. Email Notification System

Send one separate email to each employee after finalization.

### Suggested email

**Subject:** Your KGS Secret Santa Partner Has Been Revealed!

Dear {{employee_name}},

The Christmas magic has begun!

You have been assigned as the Secret Santa for:

**{{assigned_recipient_name}}**

Keep this a secret and prepare a thoughtful gift to make their Christmas special.

Happy Christmas!

**Kaizentrix Global Solutions Pvt. Ltd.**

### Email requirements

- Send an individual email to each participant.
- Never expose the full assignment list in an email.
- Do not CC or BCC all participants.
- Use a reliable email provider or company SMTP service.
- Track `Pending`, `Sent`, and `Failed` statuses.
- Retry failed messages safely.
- Avoid duplicate notifications when a job is retried.
- Keep email delivery logs.

The email must only be sent after assignments are finalized.

---

## 11. Optional Features

These features can be added after the core workflow is complete:

- Christmas countdown.
- Animated gift-box reveal.
- Employee wishlist.
- Gift budget guidance.
- Event announcements.
- Christmas photo gallery.
- Admin-managed email templates.
- Downloadable participant and event reports.
- Multiple Secret Santa events across different years.

---

## 12. Suggested Technology Stack

| Layer | Recommended technology |
|---|---|
| Frontend | Next.js with TypeScript |
| Styling | Tailwind CSS |
| UI components | Accessible React component library |
| Backend | Next.js server routes/actions or Node.js API |
| Database | PostgreSQL |
| ORM | Prisma or Drizzle |
| Authentication | Auth.js or Supabase Auth |
| Email | Resend or company SMTP |
| Hosting | Vercel or suitable Node.js hosting |
| Database hosting | Supabase or managed PostgreSQL |

Choose one clear authentication and database architecture. For example, Next.js + PostgreSQL + Prisma + Auth.js + Resend is a straightforward integrated option. Supabase can be used instead for managed PostgreSQL and authentication if preferred.

---

## 13. Database Design

Suggested tables:

### `admins`

- `id`
- `name`
- `email`
- `password_hash` or external authentication ID
- `role`
- `created_at`

### `employees`

- `id`
- `employee_code`
- `full_name`
- `email`
- `phone`
- `department`
- `designation`
- `password_hash` or external authentication ID
- `is_active`
- `email_verified_at`
- `created_at`

### `events`

- `id`
- `event_name`
- `event_year`
- `registration_open_at`
- `registration_close_at`
- `celebration_at`
- `venue`
- `status`
- `created_by`
- `created_at`

### `event_participants`

- `id`
- `event_id`
- `employee_id`
- `participation_status`
- `joined_at`

### `assignments`

- `id`
- `event_id`
- `giver_employee_id`
- `recipient_employee_id`
- `assignment_version`
- `is_finalized`
- `created_at`
- `updated_at`

Add database constraints to prevent duplicate giver assignments and duplicate recipient assignments within an event. Enforce the no-self-assignment rule in the server-side validation and, where practical, database constraints.

### `wishlists`

- `id`
- `event_id`
- `employee_id`
- `gift_preferences`
- `notes`
- `updated_at`

### `email_logs`

- `id`
- `event_id`
- `employee_id`
- `email_type`
- `delivery_status`
- `provider_message_id`
- `sent_at`
- `error_message`

### `assignment_history`

- `id`
- `event_id`
- `admin_id`
- `giver_employee_id`
- `old_recipient_employee_id`
- `new_recipient_employee_id`
- `change_reason`
- `created_at`

Use foreign keys and unique constraints to maintain data integrity.

---

## 14. Suggested API Routes

Example API structure:

| Method | Endpoint | Purpose |
|---|---|---|
| POST | `/api/auth/register` | Employee registration |
| POST | `/api/auth/login` | Login |
| POST | `/api/auth/verify-email` | Verify email |
| GET | `/api/employee/profile` | Get own profile |
| GET | `/api/employee/secret-santa` | Get own finalized recipient |
| GET | `/api/admin/employees` | List employees |
| POST | `/api/admin/employees` | Add employee |
| PATCH | `/api/admin/employees/:id` | Update employee |
| POST | `/api/admin/events` | Create event |
| POST | `/api/admin/events/:id/generate` | Generate draft assignments |
| GET | `/api/admin/events/:id/assignments` | View assignment table |
| PATCH | `/api/admin/events/:id/assignments/:giverId` | Edit a partner |
| POST | `/api/admin/events/:id/finalize` | Finalize assignments |
| POST | `/api/admin/events/:id/send-emails` | Start email notifications |
| GET | `/api/admin/events/:id/email-logs` | View email statuses |

All admin routes must enforce admin authorization on the server. Employee routes must return only the authenticated employee's own private assignment.

---

## 15. Security and Privacy Requirements

- Use secure password hashing.
- Use HTTPS in production.
- Validate and sanitize all inputs.
- Enforce role-based authorization on the server.
- Protect admin routes and sensitive API endpoints.
- Never expose all assignments through an employee-facing API.
- Never include the complete assignment list in client-side JavaScript.
- Keep email credentials and database secrets in environment variables.
- Use database transactions for assignment generation, editing, and finalization.
- Log admin changes.
- Rate-limit login and email-verification endpoints.
- Back up the database.
- Restrict access to employee personal information.

---

## 16. Development Roadmap

| Phase | Work |
|---|---|
| Phase 1 | Project setup, branding, landing page |
| Phase 2 | Employee registration and authentication |
| Phase 3 | Employee dashboard and profile |
| Phase 4 | Admin authentication and dashboard |
| Phase 5 | Employee management and event management |
| Phase 6 | Random assignment algorithm |
| Phase 7 | Admin edit/change partner feature |
| Phase 8 | Assignment validation and finalization |
| Phase 9 | Individual email notifications |
| Phase 10 | Security testing, responsive testing, deployment |

Build and test the core assignment workflow before adding decorative animations and optional features.

---

## 17. Acceptance Criteria

The project is ready for use when all of the following work correctly:

- An approved employee can register and verify their email.
- Duplicate employee registrations are rejected.
- An admin can view and manage participants.
- An admin can close registration.
- The system can generate a valid random assignment for all eligible participants.
- No employee is assigned to themselves.
- No recipient is assigned to more than one giver.
- Admin can edit a partner before finalization.
- Invalid edits are rejected with a useful explanation.
- Admin can preview and finalize the draw.
- Employees can see only their own finalized recipient.
- Each employee receives an individual email.
- Email failures can be identified and retried.
- Admin edits and draw actions are recorded.
- The website works on desktop and mobile.

---

## 18. Design Guidelines

**Recommended visual theme:**

- Primary: Dark forest green.
- Secondary: Gold.
- Supporting: White and subtle Christmas red.
- Typography: Clean, modern, readable.
- Visual elements: Gift boxes, snowflakes, Christmas lights, and subtle festive animations.
- Layout: Premium corporate design, not overly cartoonish.
- Branding: Official Kaizentrix Global Solutions logo.

The website should be responsive, accessible, and consistent across public, employee, and admin pages.

---

## 19. Final Project Summary

KGS Secret Santa 2026 is a secure, event-based employee gift exchange platform.

Its central feature is automatic random Secret Santa partner assignment, followed by an admin review and editing stage. Once the admin validates and finalizes the assignments, each employee privately receives their assigned recipient through the website and an individual email.

The application should be reusable for future KGS Christmas events by allowing admins to create a new event each year while preserving the history of previous events.

**Project tagline:**  
*Share the Joy. Surprise Someone. Celebrate Together!*

**Organization:** Kaizentrix Global Solutions Pvt. Ltd.
