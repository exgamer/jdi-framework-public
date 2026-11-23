# Images and media

Loading and showing images, camera, uploads, video and audio. A tag's finding level — `review-tags.md`.

---

## <a id="images"></a>Showing images

- Use the stack's image library with memory and disk cache (Coil, Glide, Kingfisher/Nuke, `cached_network_image`, `expo-image`/FastImage). No manual download-and-decode per view.
- Decode to the view size, not the full resolution: a 4000×3000 photo in a 100 dp thumbnail costs ~48 MB decoded (`mobile-media-unbounded`).
- Ask the server for a sized variant (`?w=300`, a thumbnail URL) when it supports one. Use a modern format (WebP, AVIF, HEIC) where supported.
- Placeholder and error image keep the layout stable. The image area has a fixed aspect ratio.
- Private images (documents, avatars of a closed account) — loaded with auth through the API client; their disk cache is cleared at logout (`architecture/lifecycle.md#session-reset`).
- Decorative images are hidden from screen readers; meaningful images have a description (`patterns/a11y.md`).

## <a id="capture"></a>Camera and picking

- Prefer the system picker and the system camera intent when the feature only needs a photo. A custom camera — only when the feature needs it (scanning, overlays).
- Picked files are copied into app storage before upload: the source URI can expire.
- Strip EXIF location and device data before upload unless the feature needs them (`patterns/privacy.md`).
- Large files are not read into memory whole: stream them.

## <a id="upload"></a>Uploads

- Compress or resize on the device by the server limit before upload (photos — long side ~2048 px, quality ~80%, unless the feature needs originals).
- Upload in a background job with network constraints (`architecture/lifecycle.md#background`); it survives leaving the screen and process death. Big files — resumable or chunked upload when the server supports it.
- Progress, cancel and retry are visible. A failed upload is not lost silently.
- Check type and size on the client for feedback; the server checks again.

## <a id="playback"></a>Video and audio

- Use the platform player (ExoPlayer/Media3, AVPlayer) or a wrapper over it. Adaptive streaming (HLS/DASH) for long video.
- Playback pauses on background unless it is background audio by design. Audio focus/session rules are followed (calls, other apps).
- Autoplay — muted, and not on cellular when the user turned it off. Respect "reduce motion" for autoplaying loops.
- Release players when the screen leaves; one player per visible video in a feed.
- Captions for video with speech (`patterns/a11y.md`).
