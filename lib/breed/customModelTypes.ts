export interface CustomModelLabel {
  id: string;
  name: string;
  kind: 'breed' | 'designer';
  parents: string[];
  /** Training photos behind this class (D-035). */
  train_images?: number;
  /** Fewer than 60 training photos: the app needs more confidence before naming it (D-035). */
  limited?: boolean;
}

export interface CustomModel {
  /** require('...tflite') asset id */
  model: number;
  inputSize: number;
  labels: CustomModelLabel[];
}
