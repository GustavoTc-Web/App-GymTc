// O quadrado é definido em pixels da imagem orientada, antes de reduzir para 512 px.
export type PhotoCrop = { x: number; y: number; size: number }
export type PhotoSize = { width: number; height: number }

export function clampCrop(image: PhotoSize, crop: PhotoCrop): PhotoCrop {
  const side = Math.min(image.width, image.height)
  const size = Math.max(Math.ceil(side / 4), Math.min(side, Math.round(crop.size)))
  return { size, x: Math.max(0, Math.min(image.width - size, Math.round(crop.x))), y: Math.max(0, Math.min(image.height - size, Math.round(crop.y))) }
}

export function centerCrop(image: PhotoSize, size = Math.min(image.width, image.height)): PhotoCrop {
  return clampCrop(image, { size, x: (image.width - size) / 2, y: (image.height - size) / 2 })
}

export function zoomCrop(image: PhotoSize, crop: PhotoCrop, zoom: number): PhotoCrop {
  const size = Math.max(1, Math.floor(Math.min(image.width, image.height) / Math.max(1, Math.min(4, zoom))))
  return clampCrop(image, { size, x: crop.x + (crop.size - size) / 2, y: crop.y + (crop.size - size) / 2 })
}

export function moveCrop(image: PhotoSize, crop: PhotoCrop, dx: number, dy: number): PhotoCrop {
  return clampCrop(image, { ...crop, x: crop.x + dx, y: crop.y + dy })
}

export type PhotoPreview = PhotoSize & { url: string }
export async function preparePhotoPreview(file: File): Promise<PhotoPreview> {
  if (!/\.(jpe?g|png|webp)$/i.test(file.name) || file.size === 0 || file.size > 3 * 1024 * 1024) {
    throw new Error('Escolha um JPEG, PNG ou WebP de até 3 MB.')
  }
  // A prévia tem a mesma orientação que o ImageOps.exif_transpose do servidor.
  const bitmap = await createImageBitmap(file, { imageOrientation: 'from-image' })
  try {
    const { width, height } = bitmap
    if (width > 4096 || height > 4096) throw new Error('Use uma imagem de até 4096 × 4096 pixels.')
    const canvas = document.createElement('canvas')
    canvas.width = width; canvas.height = height
    const context = canvas.getContext('2d')
    if (!context) throw new Error('Não foi possível preparar a prévia. Tente novamente.')
    context.fillStyle = '#0F172A'
    context.fillRect(0, 0, width, height)
    context.drawImage(bitmap, 0, 0)
    const blob = await new Promise<Blob>((resolve, reject) => canvas.toBlob(value => value ? resolve(value) : reject(new Error('Não foi possível preparar a prévia.')), 'image/png'))
    return { width, height, url: URL.createObjectURL(blob) }
  } finally { bitmap.close() }
}
