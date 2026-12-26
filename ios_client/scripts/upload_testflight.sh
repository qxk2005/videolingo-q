#!/usr/bin/env bash
set -euo pipefail

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
IOS_DIR="$(cd "${SCRIPT_DIR}/.." && pwd)"
PROJECT="${IOS_DIR}/VideoLingoRemote.xcodeproj"
SCHEME="VideoLingoRemote"
ARCHIVE_PATH="${IOS_DIR}/build/VideoLingoRemote.xcarchive"
EXPORT_PLIST="${IOS_DIR}/ExportOptions.plist"
EXPORT_PATH="${IOS_DIR}/build/export"

KEY_ID="${ASC_KEY_ID:-72UCPNUQ9K}"
KEY_PATH="${ASC_KEY_PATH:-$HOME/.appstoreconnect/private_keys/AuthKey_${KEY_ID}.p8}"
ISSUER_ID="${ASC_ISSUER_ID:-}"

mkdir -p "${IOS_DIR}/build"

AUTH_ARGS=(-allowProvisioningUpdates)
if [[ -n "${ISSUER_ID}" && -f "${KEY_PATH}" ]]; then
  AUTH_ARGS+=(-authenticationKeyPath "${KEY_PATH}" -authenticationKeyID "${KEY_ID}" -authenticationKeyIssuerID "${ISSUER_ID}")
fi

echo "==> 1. Archive Release build..."
xcodebuild \
  -project "${PROJECT}" \
  -scheme "${SCHEME}" \
  -configuration Release \
  -destination 'generic/platform=iOS' \
  -archivePath "${ARCHIVE_PATH}" \
  archive \
  "${AUTH_ARGS[@]}"

if [[ -z "${ISSUER_ID}" ]]; then
  echo "⚠️ 未设置环境变量 ASC_ISSUER_ID，已完成 Archive：${ARCHIVE_PATH}"
  echo "   请设置 ASC_ISSUER_ID 后重跑，或在 Xcode Organizer 中打开该 .xcarchive 上传 TestFlight。"
  exit 0
fi

echo "==> 2. Export & Upload to TestFlight (App Store Connect)..."
rm -rf "${EXPORT_PATH}"
xcodebuild \
  -exportArchive \
  -archivePath "${ARCHIVE_PATH}" \
  -exportOptionsPlist "${EXPORT_PLIST}" \
  -exportPath "${EXPORT_PATH}" \
  "${AUTH_ARGS[@]}"

echo "✅ 已提交上传到 App Store Connect / TestFlight！"
