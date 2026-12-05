{% macro lap_time_to_seconds(column) -%}
    case
        when {{ column }} is null or {{ column }} = '' then null
        when {{ column }} like '%:%' then
            try_cast(split_part({{ column }}, ':', 1) as integer) * 60
            + try_cast(split_part({{ column }}, ':', 2) as double)
        else try_cast({{ column }} as double)
    end
{%- endmacro %}
