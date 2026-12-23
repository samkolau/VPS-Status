# Dashboard translations

The dashboard uses JSON locale files and keeps translations separate from monitoring data.

## Adding a language

1. Copy `en.json` to a new file named with its BCP 47 locale tag, for example `ja-JP.json`.
2. Translate every value while keeping the JSON keys unchanged.
3. Add the locale tag to `SUPPORTED_LANGUAGES` in `../assets/app.js`.
4. Add an option to the language selector in `../index.html`.
5. Run the test suite. Missing keys fall back to English at runtime, but new locale files should contain the complete key set.

The default language is Simplified Chinese (`zh-CN`). The selected language is stored in the browser's local storage when available. If storage is disabled, the dashboard continues to work with the default language.

Locale files contain presentation strings only. They must never contain host metrics, credentials, or other monitoring data.
