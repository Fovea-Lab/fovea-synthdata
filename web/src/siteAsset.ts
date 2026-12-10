export const galleryMode = import.meta.env.MODE === 'gallery'

export function siteAsset(path: string) {
  return import.meta.env.BASE_URL + path.replace(/^\//, '')
}
