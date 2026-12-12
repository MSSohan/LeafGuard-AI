"""Train a multi-class plant leaf classifier from a folder of class subfolders.
Expected: dataset/<class_name>/*.jpg. Class names can be e.g. Tomato___Early_blight.
Run: python train.py --data dataset --epochs 20
"""
import argparse, json
from pathlib import Path
import tensorflow as tf

parser = argparse.ArgumentParser()
parser.add_argument('--data', default='dataset', help='Folder with class-name subfolders')
parser.add_argument('--epochs', type=int, default=20)
parser.add_argument('--batch', type=int, default=32)
args = parser.parse_args()
root = Path(__file__).resolve().parent
data_dir = Path(args.data)
if not data_dir.is_absolute():
    data_dir = root / data_dir
if not data_dir.exists():
    raise SystemExit(f'Dataset folder not found: {data_dir}')

img_size = (224, 224)
train_ds = tf.keras.utils.image_dataset_from_directory(
    data_dir, validation_split=0.2, subset='training', seed=42,
    image_size=img_size, batch_size=args.batch, label_mode='categorical')
val_ds = tf.keras.utils.image_dataset_from_directory(
    data_dir, validation_split=0.2, subset='validation', seed=42,
    image_size=img_size, batch_size=args.batch, label_mode='categorical')
class_names = train_ds.class_names
(root / 'labels.json').write_text(json.dumps(class_names, indent=2), encoding='utf-8')
AUTOTUNE = tf.data.AUTOTUNE
train_ds = train_ds.prefetch(AUTOTUNE)
val_ds = val_ds.prefetch(AUTOTUNE)

augment = tf.keras.Sequential([
    tf.keras.layers.RandomFlip('horizontal'),
    tf.keras.layers.RandomRotation(0.08),
    tf.keras.layers.RandomZoom(0.10),
])
base = tf.keras.applications.MobileNetV2(
    input_shape=(224, 224, 3), include_top=False, weights='imagenet')
base.trainable = False
inputs = tf.keras.Input(shape=(224, 224, 3))
x = augment(inputs)
x = tf.keras.applications.mobilenet_v2.preprocess_input(x)
x = base(x, training=False)
x = tf.keras.layers.GlobalAveragePooling2D()(x)
x = tf.keras.layers.Dropout(0.25)(x)
outputs = tf.keras.layers.Dense(len(class_names), activation='softmax')(x)
model = tf.keras.Model(inputs, outputs)
model.compile(optimizer=tf.keras.optimizers.Adam(1e-3),
             loss='categorical_crossentropy', metrics=['accuracy'])
callbacks = [
    tf.keras.callbacks.EarlyStopping(patience=4, restore_best_weights=True, monitor='val_accuracy'),
    tf.keras.callbacks.ModelCheckpoint(root / 'model.keras', save_best_only=True, monitor='val_accuracy')]
model.fit(train_ds, validation_data=val_ds, epochs=args.epochs, callbacks=callbacks)
print('Saved model.keras and labels.json in', root)
print('Classes:', class_names)
