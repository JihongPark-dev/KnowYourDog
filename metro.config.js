// Learn more https://docs.expo.dev/guides/customizing-metro
const { getDefaultConfig } = require('expo/metro-config');

const config = getDefaultConfig(__dirname);

// Bundle TensorFlow Lite models (assets/models/*.tflite) as assets.
config.resolver.assetExts.push('tflite');

module.exports = config;
