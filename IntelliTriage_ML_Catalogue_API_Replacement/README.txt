INTELLITRIAGE - ML DISEASE CATALOGUE API (FULL REPLACEMENT)

This package replaces the complete backend app.py with the exact app.py structure
previously supplied in the conversation, adding the catalogue route import and
blueprint registration. It also installs the complete ml_disease_catalogue.py
route module into the correct routes folder.

INSTALLATION
1. Extract this ZIP into a new folder, for example:
   D:\IntelliTriage_ML_Catalogue_API_Replacement
   Do NOT extract over the project root.

2. Open PowerShell and run:
   Set-ExecutionPolicy -Scope Process Bypass -Force
   & "D:\IntelliTriage_ML_Catalogue_API_Replacement\Apply_ML_Catalogue_API_Replacement.ps1"

   Change the extracted folder path in the second line only if you used a different
   extraction location.

3. The installer makes a timestamped backup under:
   D:\IntelliTriage\backups\ml_catalogue_api_YYYYMMDD_HHMMSS

4. It installs both complete files and runs Python syntax verification.

5. Restart Flask from the existing backend terminal.

NO DATABASE MIGRATION IS REQUIRED. The 41-row catalogue table already exists.

API ROUTES (ADMIN ONLY)
GET   /api/admin/ml-disease-catalogue
GET   /api/admin/ml-disease-catalogue/<presentation_key>
POST  /api/admin/ml-disease-catalogue
PATCH /api/admin/ml-disease-catalogue/<presentation_key>

The catalogue APIs do not approve clinical mappings and do not modify
clinical_specialty_routes. They reuse verify_user(), user_roles.role='admin',
and get_admin_client() from the current project.
