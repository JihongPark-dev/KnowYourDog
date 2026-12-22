import { Directory, File, Paths } from 'expo-file-system';

/**
 * Copies a picked/scanned photo into the app's document directory. Image-picker results live in a cache
 * folder the OS may clear, so the profile would lose its photo without this. Returns the new file URI.
 */
export async function saveDogPhoto(sourceUri: string, previousUri?: string | null): Promise<string> {
  const dir = new Directory(Paths.document, 'dog');
  dir.create({ idempotent: true, intermediates: true });
  const ext = /\.(png|jpe?g|heic|webp)$/i.exec(sourceUri)?.[1]?.toLowerCase() ?? 'jpg';
  const dest = new File(dir, `photo-${Date.now()}.${ext}`);
  await new File(sourceUri).copy(dest);
  if (previousUri && previousUri !== dest.uri) {
    try {
      const old = new File(previousUri);
      if (old.exists && old.uri.startsWith(dir.uri)) old.delete();
    } catch {
      // best effort: an orphaned old photo is harmless
    }
  }
  return dest.uri;
}

/** Deletes a profile photo saved by saveDogPhoto (never touches files outside the app's dog folder). */
export function deleteDogPhoto(uri: string | null | undefined): void {
  if (!uri) return;
  try {
    const dir = new Directory(Paths.document, 'dog');
    const file = new File(uri);
    if (file.exists && file.uri.startsWith(dir.uri)) file.delete();
  } catch {
    // best effort
  }
}
