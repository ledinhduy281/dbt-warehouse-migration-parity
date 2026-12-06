-- =============================================================================
-- dbt-audit-helper Parity Comparison Analysis
-- =============================================================================
-- Compile with: cd dbt_project && dbt compile --profiles-dir . --select parity_audit_helper
-- Then execute the compiled SQL in target/compiled/... against PostgreSQL to inspect
-- row-level match/mismatch counts using dbt's standard audit_helper package!
-- =============================================================================

{% set old_relation = adapter.get_relation(
    database=target.database,
    schema='legacy',
    identifier='mart_account_arr'
) %}

{% set new_relation = ref('mart_account_arr') %}

{% if old_relation is not none %}
{{ audit_helper.compare_relations(
    a_relation=old_relation,
    b_relation=new_relation,
    primary_key='account_code'
) }}
{% else %}
select 'legacy.mart_account_arr not found — run `make seed` first' as status
{% endif %}
