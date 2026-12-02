// After `npm run apk`: tells the bot which app version /app serves (pokebot/activity/downloads/version.json), so
// older installs show "new version available". The version is versionCode in android/app/build.gradle.
const fs = require("fs");
const path = require("path");
const gradle = fs.readFileSync(path.join(__dirname, "..", "android", "app", "build.gradle"), "utf8");
const code = Number((gradle.match(/versionCode\s+(\d+)/) || [])[1]);
const name = (gradle.match(/versionName\s+"([^"]+)"/) || [])[1];
const out = path.join(__dirname, "..", "..", "pokebot", "activity", "downloads", "version.json");
fs.writeFileSync(out, JSON.stringify({ version_code: code, version_name: name }) + "\n");
console.log(`version.json: ${code} (${name})`);
