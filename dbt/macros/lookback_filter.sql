{% macro lookback_filter(column) %}
    {{ column }} >= date_sub(current_date('America/Chicago'), interval {{ var('lookback_days', 10) }} day)
{% endmacro %}
