-- Two schemas: LANDING holds the newest files, ANALYTICS holds the clean history people query.
create database if not exists standby;
use database standby;
create schema if not exists landing;
create schema if not exists analytics;

create stage if not exists landing.files;

create or replace table landing.dim_station (
    station_id number(4, 0), station_name varchar, primary_line number(1, 0), lines varchar,
    is_interchange boolean, weekday_usage number(8, 0), latitude float, longitude float);

create or replace table landing.dim_shift (
    shift_id number(2, 0), shift_name varchar, day_type varchar, daypart varchar,
    start_hour number(2, 0), end_hour number(2, 0), hours_per_day number(2, 0));

create or replace table landing.dim_delay_code (
    delay_code varchar, description varchar, category varchar,
    is_crew_addressable boolean, is_in_published_list boolean);

create or replace table landing.fct_incident (
    incident_id varchar, service_date date, shift_id number(2, 0), service_hour number(2, 0),
    station_id number(4, 0), line number(1, 0), delay_code varchar,
    delay_minutes number(5, 0), gap_minutes number(5, 0));

create table if not exists analytics.dim_station like landing.dim_station;
create table if not exists analytics.dim_shift like landing.dim_shift;
create table if not exists analytics.dim_delay_code like landing.dim_delay_code;

-- Clustered by date because almost every question filters on a period.
create table if not exists analytics.fct_incident (
    incident_id varchar, service_date date, shift_id number(2, 0), service_hour number(2, 0),
    station_id number(4, 0), line number(1, 0), delay_code varchar,
    delay_minutes number(5, 0), gap_minutes number(5, 0), updated_at timestamp_ntz)
    cluster by (service_date);
