INTELLITRIAGE INITIAL INTEGRATION PACK

This pack contains:
1. apply_initial_scope_alignment.py
   Applies the agreed initial-release scope change to the clinical release
   readiness service and its focused tests. It removes nurse feedback from
   required release approval gates while preserving doctor feedback and the
   classification-disabled safeguard.

2. INITIAL_INTEGRATION_STATUS.md
   Records the current branch comparison, published API route inventory,
   integration blockers, member workstreams, and scope decisions.

SAFE USE
- Start from an up-to-date local main branch and create a new integration
  branch before running the script.
- Run the script from the IntelliTriage repository root.
- Review the resulting git diff before committing.
- Run the focused clinical release-readiness test module.

The pack does not merge branches or change another member's backend routes.
