{{ config(materialized='view') }}
select * from read_parquet('warehouse/2024-*.parquet')
