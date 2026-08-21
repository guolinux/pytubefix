"""
Core module for downloading YouTube video data using Content-Type application/vnd.yt-ump
and assembling the media chunks into an MP4 file.
"""

import logging
from typing import Optional, Callable

from pytubefix.sabr.core.UMP import UMP
from pytubefix.sabr.core.chunked_data_buffer import ChunkedDataBuffer
from pytubefix.sabr.video_streaming.media_header import MediaHeader

logger = logging.getLogger(__name__)

UMP_CONTENT_TYPE = "application/vnd.yt-ump"


def build_ump_headers() -> dict:
    """Return standard headers for YouTube UMP requests."""
    return {
        "User-Agent": "Mozilla/5.0",
        "accept-language": "en-US,en",
        "Content-Type": UMP_CONTENT_TYPE,
    }


def parse_ump_response_to_mp4(response_bytes: bytes, write_chunk: Callable[[bytes], None]) -> dict:
    """
    Parse a binary UMP response stream and pass extracted media chunks to write_chunk.
    Returns metadata gathered from UMP parts.
    """
    header_id_map = {}
    media_chunk_count = 0
    total_bytes = 0

    ump = UMP(ChunkedDataBuffer([response_bytes]))

    def handle_part(part):
        nonlocal media_chunk_count, total_bytes
        part_type = part.get('type')
        data = part.get('data')

        # PART.MEDIA_HEADER = 20
        if part_type == 20:
            if data and data.chunks:
                media_header = MediaHeader.decode(list(data.chunks[0]))
                if media_header.headerId is not None and media_header.formatId:
                    header_id_map[media_header.headerId] = media_header.formatId

        # PART.MEDIA = 21
        elif part_type == 21:
            if data and data.can_read_bytes(0, 1):
                header_id = data.get_uint8(0)
                stream_data = data.split(1)['remaining_buffer']
                if stream_data.chunks:
                    chunk = b"".join(bytes(c) for c in stream_data.chunks)
                    write_chunk(chunk)
                    media_chunk_count += 1
                    total_bytes += len(chunk)

    ump.parse(handle_part)

    return {
        "media_chunk_count": media_chunk_count,
        "total_bytes": total_bytes,
        "header_id_map": header_id_map
    }


def download_ump_as_mp4(
    url_or_video_id: str,
    output_path: str = "output.mp4",
    itag: Optional[int] = None
) -> str:
    """
    Download video/audio data for a YouTube video using Content-Type application/vnd.yt-ump
    and process it directly into an MP4 file.

    :param url_or_video_id: YouTube video URL or ID.
    :param output_path: Output file path for the MP4 file.
    :param itag: Optional itag format selector.
    :return: Output file path.
    """
    from pytubefix.__main__ import YouTube

    if "youtube.com" in url_or_video_id or "youtu.be" in url_or_video_id:
        yt = YouTube(url_or_video_id)
    else:
        yt = YouTube.from_id(url_or_video_id)

    # Find SABR stream or fallback to first available stream
    stream = None
    if itag:
        stream = yt.streams.get_by_itag(itag)
    if not stream:
        sabr_streams = [s for s in yt.streams if s.is_sabr]
        stream = sabr_streams[0] if sabr_streams else yt.streams.first()

    if not stream:
        raise ValueError(f"No valid stream found for video {url_or_video_id}")

    # Ensure SABR mode is enabled for the stream
    stream.is_sabr = True

    stream.download(filename=output_path, skip_existing=False)

    logger.info("Successfully downloaded application/vnd.yt-ump media to %s", output_path)
    return output_path
