[![Welcome Z Daily Message](https://github.com/NFCsamurai/Discord-Home-Lab/actions/workflows/workflow-template.yml/badge.svg?event=schedule)](https://github.com/NFCsamurai/Discord-Home-Lab/actions/workflows/workflow-template.yml)

# Discord Home Server
**Description:**
Automation scripts and workflows for a personal Discord server that I use to organize my life.

## [What is *welcome-bot*?](https://github.com/NFCsamurai/Discord-Home-Lab/tree/main/welcome-bot)
**Description:**
**Welcome-bot** is a messaging system that sends me a daily briefing when I wake up. It displays the local weather and syncs with my Google Calendar using **iCal** to show the date and my events for the day, with custom greetings on holidays.

*Example preview (the black bars are added to redact personal location info for safety):*

<img width="50%" src="https://raw.githubusercontent.com/NFCsamurai/Discord-Home-Lab/main/ReadMeImages/Untitled.jpg" alt="Welcome-bot preview">

## [What is *Morning-Tech*?](https://github.com/NFCsamurai/Discord-Home-Lab/tree/main/morning-tech)
**Description:**
**Morning-Tech** is an automated morning news feed that runs at 4:00 AM via GitHub Actions. It pulls the top 4 tech headlines across **Hacker News**, **Ars Technica**, and **The Verge** using RSS feeds, tracks previously sent links so there are never duplicates, and formats everything into a clean Discord embed.

*Example*

<img width="50%" src=https://github.com/NFCsamurai/Discord-Home-Lab/blob/1b23cc4d2357cda3e06a5edd561607c2496fbc1a/ReadMeImages/news.jpg>


## Setup & Configuration

To run these workflows in your own fork, add the required **Secrets** (sensitive credentials) and **Variables** (general configuration) in your GitHub repository settings.

### 1. Workflow Environment Block
Make sure your GitHub Actions workflow `.yml` includes the following `env:` mapping:

```yaml
env:
  DISCORD_USER_ID: ${{ vars.DISCORD_USER_ID }}
  DISCORD_BOT_TOKEN: ${{ secrets.DISCORD_BOT_TOKEN }}
  DAILY_CHANNEL_ID: ${{ vars.DAILY_CHANNEL_ID }}
  GREETINGS_CHANNEL_ID: ${{ vars.GREETINGS_CHANNEL_ID }}
  TIMEZONE: ${{ vars.TIMEZONE }}
  WEATHER_LOCATION: ${{ vars.WEATHER_LOCATION }}
  WEATHER_LATITUDE: ${{ vars.WEATHER_LATITUDE }}
  WEATHER_LONGITUDE: ${{ vars.WEATHER_LONGITUDE }}
  TEMPERATURE_UNIT: ${{ vars.TEMPERATURE_UNIT }}
  HOLIDAY_COUNTRY: ${{ vars.HOLIDAY_COUNTRY }}
  GOOGLE_CALENDAR_ICAL_URL: ${{ secrets.GOOGLE_CALENDAR_ICAL_URL }}
