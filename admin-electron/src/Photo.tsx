import { useEffect, useState } from 'react'
import type { ReactNode } from 'react'
import { api, isPrivatePhoto, publicPhotoUrl } from './api'

/** <img> не може да прати Authorization: частните снимки се теглят с токена и се показват като blob: адрес. */
export default function Photo({ path, className, fallback }: { path: string | null; className: string; fallback: ReactNode }) {
  const [blobUrl, setBlobUrl] = useState<string | null>(null)
  useEffect(() => {
    if (!isPrivatePhoto(path)) return
    let url: string | null = null
    let cancelled = false
    api.blob(path).then((blob) => {
      if (cancelled) return
      url = URL.createObjectURL(blob)
      setBlobUrl(url)
    }).catch(() => {})
    return () => {
      cancelled = true
      setBlobUrl(null)
      if (url) URL.revokeObjectURL(url)
    }
  }, [path])
  const src = publicPhotoUrl(path) ?? blobUrl
  return src ? <img src={src} alt="" className={className} /> : <>{fallback}</>
}
