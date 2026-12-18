export interface CustomModelLabel {
  id: string;
  name: string;
  kind: 'breed' | 'designer';
  parents: string[];
}

export interface CustomModel {
  /** require('...tflite') asset id */
  model: number;
  inputSize: number;
  labels: CustomModelLabel[];
}
