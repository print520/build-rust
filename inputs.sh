set -euo pipefail
task="$RUNNER_TEMP/task.json"
job=$(jq -er '.job' < "$task" | tr -d '\r')
platform=$(jq -er '.platform' < "$task" | tr -d '\r')
case "$job:$platform" in
  probe:android) echo job=probe >> "$GITHUB_OUTPUT"; exit 0 ;;
  android-tests:android|build-android:android|build-windows:windows|build-linux:linux|build-macos:macos|build-ios:ios) ;;
  *) echo "Invalid build target"; exit 1 ;;
esac

echo "job=$job" >> "$GITHUB_OUTPUT"
if [[ "$platform" == windows ]]; then
  arch=$(jq -er '.arch // "amd64"' < "$task" | tr -d '\r')
  case "$arch" in
    amd64) target=x86_64-pc-windows-msvc ;;
    arm64) target=aarch64-pc-windows-msvc ;;
    *) exit 1 ;;
  esac
  printf 'WINDOWS_ARCH=%s\nWINDOWS_TARGET=%s\n' "$arch" "$target" >> "$GITHUB_ENV"
fi

jq -e '[.inputs | .app_id, .display_name, .version, .icon_url, .trayicon_url, .identifier, .core_name] |
  all(. == null or (type == "string" and (explode | all(. >= 32))))' < "$task" >/dev/null
for field in app_id display_name version icon_url trayicon_url identifier core_name; do
  value=$(jq -r --arg field "$field" '.inputs[$field] // ""' < "$task" | tr -d '\r')
  if [[ -n "$value" ]]; then printf '::add-mask::%s\n' "${value//%/%25}"; fi
  key=$(printf '%s' "$field" | tr '[:lower:]' '[:upper:]')
  printf 'NB_%s=%s\n' "$key" "$value" >> "$GITHUB_ENV"
  export "$key=$value"
done
export PLATFORM="$platform" TRAY_ICON_URL="$TRAYICON_URL"
export PLATFORM_TASK_ID="$(jq -er '.request' < "$task" | tr -d '\r')"
GITHUB_EVENT_NAME=workflow_dispatch GITHUB_EVENT_PATH="$task" python scripts/validate_platform_build.py
