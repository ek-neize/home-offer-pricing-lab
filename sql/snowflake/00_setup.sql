-- Run once in a Snowflake worksheet (Projects -> Worksheets) as ACCOUNTADMIN, the role a trial account starts with.
-- Creates the compute, storage and loading objects for the project, plus a credit cap so the trial can't overspend.

-- Compute: the smallest warehouse, paused after 60 idle seconds (you pay only while queries run)
CREATE WAREHOUSE IF NOT EXISTS HOME_PRICING_WH
  WAREHOUSE_SIZE = 'XSMALL'
  AUTO_SUSPEND = 60
  AUTO_RESUME = TRUE
  INITIALLY_SUSPENDED = TRUE;

-- Cost guardrail: notify at 75% and suspend the warehouse at 100% of 10 credits per month
CREATE RESOURCE MONITOR IF NOT EXISTS HOME_PRICING_MONITOR
  WITH CREDIT_QUOTA = 10
  FREQUENCY = MONTHLY
  START_TIMESTAMP = IMMEDIATELY
  TRIGGERS ON 75 PERCENT DO NOTIFY
           ON 100 PERCENT DO SUSPEND;
ALTER WAREHOUSE HOME_PRICING_WH SET RESOURCE_MONITOR = HOME_PRICING_MONITOR;

-- Storage: RAW holds files exactly as downloaded; ANALYTICS holds the modelled tables
CREATE DATABASE IF NOT EXISTS HOME_PRICING;
CREATE SCHEMA IF NOT EXISTS HOME_PRICING.RAW;
CREATE SCHEMA IF NOT EXISTS HOME_PRICING.ANALYTICS;

-- Loading: how to read the King County CSVs, and an internal stage to upload them to
CREATE FILE FORMAT IF NOT EXISTS HOME_PRICING.RAW.KC_CSV
  TYPE = CSV
  SKIP_HEADER = 1
  FIELD_OPTIONALLY_ENCLOSED_BY = '"'
  EMPTY_FIELD_AS_NULL = TRUE
  ENCODING = 'UTF8'
  REPLACE_INVALID_CHARACTERS = TRUE;   -- a few buyer/seller names contain broken UTF-8 bytes

CREATE STAGE IF NOT EXISTS HOME_PRICING.RAW.KC_STAGE
  FILE_FORMAT = HOME_PRICING.RAW.KC_CSV;

-- The .txt extracts (ResBldg, Parcel) are tab-separated
-- County extracts are written literally: no quoting and no escape characters.
-- (Seen in the data: a property name that is a single backslash, and names starting with a double quote.)
CREATE FILE FORMAT IF NOT EXISTS HOME_PRICING.RAW.KC_TSV
  TYPE = CSV
  FIELD_DELIMITER = '\t'
  SKIP_HEADER = 1
  FIELD_OPTIONALLY_ENCLOSED_BY = NONE
  ESCAPE_UNENCLOSED_FIELD = NONE
  ESCAPE = NONE
  EMPTY_FIELD_AS_NULL = TRUE
  ENCODING = 'UTF8'
  REPLACE_INVALID_CHARACTERS = TRUE;
