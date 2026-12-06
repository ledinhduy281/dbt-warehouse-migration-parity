{% macro normalize_code(column_name) %}
    {#
        Standardizes business keys / codes in the STAGING layer so PostgreSQL
        (case-sensitive, trailing-space-sensitive) matches T-SQL CI_AS semantics
        deterministically across all downstream joins.
    #}
    upper(trim(cast({{ column_name }} as text)))
{% endmacro %}

{% macro normalize_enum(column_name) %}
    {#
        Standardizes status/enum strings in the STAGING layer to lowercase trimmed text.
    #}
    lower(trim(cast({{ column_name }} as text)))
{% endmacro %}
