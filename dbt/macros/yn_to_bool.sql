{% macro yn_to_bool(column) %}
    coalesce({{ column }} = 'Y', false)
{% endmacro %}
