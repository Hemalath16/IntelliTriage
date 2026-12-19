# IntelliTriage demo data setup and safe reset

## Recommendation

Use a separate Supabase development or staging project for a clean demo. Creating
test profiles can make the workflow easier to verify, but deleting patient
records does **not** fix doctor mapping. Mapping is driven by approved
disease-to-specialty routes and eligible doctor profiles, availability, and
schedules.

Do not run this reset against production or real patient/staff data. Do not
delete the database schema, Auth users, or audit history as a shortcut. No rows
have been deleted as part of preparing this guide.

## Records needed for a complete mapping demo

| Record | Create through | Required details | Why it is needed |
|---|---|---|---|
| Admin account | Keep the existing authorized admin, or use the configured first-admin setup | Verified administrator identity and unique login email | Approves new staff profiles. Do not remove the only working admin. |
| Doctor account/profile | Staff Registration page (`/register`) | Full name, date of birth, phone, unique email, password, role `doctor`, qualification, real professional registration number, and exact specialization | Registration creates an Auth account and a pending `staff_profiles` row. An admin must approve it before doctor features work. Use real credentials only for real clinicians; demo accounts belong only in an isolated test project. |
| Nurse profile | Staff Registration page | Same identity fields, role `nurse`, qualification, real registration number | An approved nurse can select a patient visit and request a mapped doctor. |
| Receptionist profile | Staff Registration page | Identity fields and role `receptionist` | The project permits receptionist accounts to register patients. |
| Doctor availability | Doctor Dashboard → My Availability | Set `AVAILABLE` when the doctor is actually available | Missing or unavailable status does not qualify a doctor for recommendations. |
| Doctor schedule | Doctor Dashboard → My Availability | Active weekday, start/end time, and timezone; weekday values are Monday `0` through Sunday `6`; timezone defaults to `Asia/Kolkata` | The route matcher only returns doctors whose active schedule covers the current time. |
| Clinical route | Doctor Dashboard → Clinical Routing (`/doctor/clinical-mappings`) | Exact `presentation_key` from the candidate list, hospital-approved department, the doctor's registered specialization, a genuine clinical source reference, and explicit review confirmation | A route must be active and `APPROVED` before it can produce doctor recommendations. Each condition needs its own reviewed route. |
| Demo patient and visit | Registered Patients, signed in as receptionist | Test-only name/contact details, date of birth, gender, address; then a visit with saved symptoms | Supports an end-to-end prediction/assignment demo. Patient records are not used to decide a disease-to-specialty route. |

### Route entry template

Use the exact key shown by the Doctor Dashboard → Clinical Routing candidate
list. Do not guess keys or select a specialty just to make a route appear.

| Candidate key | Display condition | Approved department | Doctor's registered specialization | Clinical source reference | Doctor reviewed |
|---|---|---|---|---|---|
| Copy from candidate list | Copy from candidate list | Enter the hospital's approved department | Must match the doctor's profile | Cite the real protocol/guideline reviewed | Confirm only after review |

The route workflow enforces the approved doctor's specialization and requires
the doctor to confirm the clinical source. A profile registration number or a
doctor's existence by itself does not create a disease route.

## Safe creation order

1. Confirm the app is connected to a dedicated development/staging Supabase
   project. Keep the project schema and migrations intact.
2. Keep at least one working administrator account.
3. Register the doctor, nurse, and (if needed) receptionist through the app.
   Do not insert directly into `auth.users`, `staff_profiles`, or `user_roles`.
4. Sign in as admin and approve each pending staff profile. The approval RPC
   creates the approved role/staff code relationship.
5. Sign in as the doctor. Set current availability and add an active schedule.
6. In Clinical Routing, review the exact prediction candidates and create an
   evidence-backed route for each relevant candidate.
7. Register a clearly test-only patient, create a visit, and save its symptoms.
8. Sign in as nurse, generate a research prediction, and confirm every
   candidate reports an approved route before requesting a doctor.
9. Sign in as the doctor to accept the request. This is the point where the
   assigned patient appears in the Doctor Dashboard.

## Deleting disposable test records only

Supabase foreign keys use `RESTRICT`, `CASCADE`, and `SET NULL` in different
places. First identify exact disposable test record IDs and inspect the live
foreign keys. Never run an unfiltered `DELETE`, `TRUNCATE`, or `CASCADE` reset
against the shared project.

### 1. Back up and identify test rows

Export the selected test rows and confirm they contain no real patient, clinician,
or audit data. Use exact UUIDs from the app. Do not rely on a name or an email
prefix alone to decide that a record is disposable.

### 2. Inspect referencing tables in Supabase SQL Editor

This query is read-only. Run it before planning a deletion, because core tables
such as `patients`, `visits`, `staff_profiles`, and `user_roles` are defined by
the connected Supabase project and may have local custom relationships.

```sql
SELECT
    c.conrelid::regclass AS referencing_table,
    a.attname AS referencing_column,
    c.confrelid::regclass AS referenced_table,
    pg_get_constraintdef(c.oid) AS foreign_key_rule
FROM pg_constraint AS c
JOIN LATERAL unnest(c.conkey) WITH ORDINALITY AS key_col(attnum, ord)
    ON true
JOIN pg_attribute AS a
    ON a.attrelid = c.conrelid
   AND a.attnum = key_col.attnum
WHERE c.contype = 'f'
  AND c.confrelid IN (
      'public.patients'::regclass,
      'public.visits'::regclass,
      'auth.users'::regclass
  )
ORDER BY c.confrelid::regclass::text, c.conrelid::regclass::text;
```

### 3. Remove patient demo data by exact IDs, child rows first

For a test patient, plan the deletion in this order, including only tables that
the read-only foreign-key query confirms exist and reference the selected IDs:

1. Delete test-only prediction feedback.
2. Delete test-only doctor assignment rows.
3. Delete test-only prediction result rows (including the demo prediction
   table).
4. Delete test-only triage assessments and assessment sessions.
5. Delete test-only clinical observations, symptoms, vital signs, and medical
   history rows.
6. Delete the test visit rows.
7. Delete the test patient row.

Apply the project-specific UUID filters at every step. If a row is linked to a
non-test record or the foreign-key inventory is unclear, stop and keep it. Do
not remove the migration tables or schema to reset demo data.

### 4. Remove a disposable staff test account only if necessary

Prefer keeping staff history and registering a new test account with a unique
email. If a test account must be removed, first verify it is not the sole admin
and has no real assignments, prediction feedback, approval evidence, or audit
history. Resolve referencing rows according to the inspected foreign keys, then
remove the Auth account through Supabase Auth administration so the linked
account is handled consistently. Do not delete only `staff_profiles` or only
`user_roles`; that leaves a partial login/authorization record.

## Expected result

For doctor recommendations to appear, the selected visit must have a saved
prediction, each relevant candidate must have an active approved route, and a
matching doctor must have an approved profile, current availability, and an
active schedule. Patient deletion/recreation alone changes none of those route
requirements.
