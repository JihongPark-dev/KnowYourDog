import { Buffer } from 'buffer';
import { ImageManipulator, SaveFormat } from 'expo-image-manipulator';
import * as jpeg from 'jpeg-js';
import type { TfliteModel } from 'react-native-fast-tflite';

import { CUSTOM_MODEL } from './customModel';
import { imagenetDogMass, infoFromLabels, POSTPROCESS, toBreedResult, toShares } from './postprocess';
import type { BreedClassifier, BreedInfo, BreedResult, Engine } from './types';

/**
 * On-device classifier.
 *  - Gate + fallback: MobileNet v1 (ImageNet, quantized uint8). Decides "is there a dog?" and, when no
 *    custom model is installed, also provides the 118-breed result.
 *  - Custom: the fine-tuned breed model from ml/ (float32 input 0..255, softmax over its own labels),
 *    installed by `python -m kyd_ml.install_model`.
 * Requires a development build (not Expo Go).
 */
export class TfliteBreedClassifier implements BreedClassifier {
  readonly engine: Engine;

  constructor(
    private readonly gate: TfliteModel,
    private readonly custom: { model: TfliteModel; inputSize: number; breeds: BreedInfo[] } | null,
  ) {
    this.engine = custom ? 'tflite-custom' : 'tflite-mobilenet-v1';
  }

  async classify(imageUri: string): Promise<BreedResult> {
    const gateProbs = dequantize(await runModel(this.gate, imageUri, 224));
    if (!this.custom) return toBreedResult(gateProbs, this.engine);

    const dogMass = imagenetDogMass(gateProbs);
    if (dogMass < POSTPROCESS.minDogConfidence) return { kind: 'no-dog', dogConfidence: dogMass, engine: this.engine };
    const probs = new Float32Array(await runModel(this.custom.model, imageUri, this.custom.inputSize));
    return { kind: 'ok', shares: toShares(probs, this.custom.breeds), dogConfidence: dogMass, engine: this.engine };
  }
}

/** Quantized softmax output: scale 1/256, zero point 0. */
function dequantize(buf: ArrayBuffer): Float32Array {
  const raw = new Uint8Array(buf);
  const out = new Float32Array(raw.length);
  for (let i = 0; i < raw.length; i++) out[i] = raw[i] / 256;
  return out;
}

async function runModel(model: TfliteModel, uri: string, size: number): Promise<ArrayBuffer> {
  const rgb = await imageToRgbUint8(uri, size);
  const input =
    model.inputs[0]?.dataType === 'float32' ? Float32Array.from(rgb) : rgb; // both use the 0..255 range
  const [out] = await model.run([input.buffer as ArrayBuffer]);
  return out;
}

/** Resize to size×size, decode JPEG, and drop the alpha channel → HWC uint8 RGB. */
async function imageToRgbUint8(uri: string, size: number): Promise<Uint8Array> {
  const ref = await ImageManipulator.manipulate(uri).resize({ width: size, height: size }).renderAsync();
  const saved = await ref.saveAsync({ format: SaveFormat.JPEG, compress: 1, base64: true });
  if (!saved.base64) throw new Error('Image manipulator returned no base64 data');

  const decoded = jpeg.decode(Buffer.from(saved.base64, 'base64'), { useTArray: true });
  const rgb = new Uint8Array(size * size * 3);
  for (let src = 0, dst = 0; src < decoded.data.length; src += 4) {
    rgb[dst++] = decoded.data[src];
    rgb[dst++] = decoded.data[src + 1];
    rgb[dst++] = decoded.data[src + 2];
  }
  return rgb;
}

export async function loadTfliteClassifier(): Promise<TfliteBreedClassifier> {
  // Required lazily so Expo Go / web (no native module) can fall back to the demo classifier.
  const { loadTensorflowModel } = require('react-native-fast-tflite') as typeof import('react-native-fast-tflite');
  const gate = await loadTensorflowModel(require('../../assets/models/mobilenet_v1_1.0_224_quant.tflite'), []);
  let custom = null;
  if (CUSTOM_MODEL) {
    try {
      const model = await loadTensorflowModel(CUSTOM_MODEL.model, []);
      custom = { model, inputSize: CUSTOM_MODEL.inputSize, breeds: infoFromLabels(CUSTOM_MODEL.labels) };
    } catch (e) {
      console.warn('[breed] custom model failed to load; using ImageNet model only', e);
    }
  }
  return new TfliteBreedClassifier(gate, custom);
}
