{# Overrides dbt's default dataset naming.
   prod: crash_<schema>, e.g. crash_staging, crash_marts
   dev (and any other target): the dataset from profiles.yml, e.g. crash_dev #}
{% macro generate_schema_name(custom_schema_name, node) -%}
    {%- if target.name == 'prod' and custom_schema_name is not none -%}
        crash_{{ custom_schema_name | trim }}
    {%- else -%}
        {{ target.schema }}
    {%- endif -%}
{%- endmacro %}
