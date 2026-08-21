from unittest import mock
import os
import tempfile

from pytubefix.sabr import (
    build_ump_headers,
    parse_ump_response_to_mp4,
    download_ump_as_mp4,
    UMP_CONTENT_TYPE,
)


def test_build_ump_request_headers():
    headers = build_ump_headers()
    assert headers["Content-Type"] == UMP_CONTENT_TYPE
    assert headers["Content-Type"] == "application/vnd.yt-ump"
    assert "User-Agent" in headers


def test_parse_ump_media_chunks_to_mp4():
    # Construct a synthetic UMP frame with part 21 (MEDIA)
    # UMP frame format: part_type (varint), part_size (varint), data
    # Part 21 (1 byte varint: 0x15), part size 5 (varint: 0x05)
    # Part 21 data: header_id (1 byte: 0x01) + media bytes (4 bytes: b'test')
    raw_ump_data = bytes([0x15, 0x05, 0x01]) + b'test'

    collected_chunks = []

    def write_chunk(chunk):
        collected_chunks.append(chunk)

    result = parse_ump_response_to_mp4(raw_ump_data, write_chunk)

    assert result["media_chunk_count"] == 1
    assert result["total_bytes"] == 4
    assert collected_chunks == [b'test']


def test_download_ump_as_mp4_integration():
    mock_yt = mock.MagicMock()
    mock_stream = mock.MagicMock()
    mock_stream.is_sabr = True

    class MockQuery(list):
        def get_by_itag(self, itag):
            return None
        def first(self):
            return self[0]

    mock_yt.streams = MockQuery([mock_stream])

    with tempfile.TemporaryDirectory() as tmpdir:
        output_path = os.path.join(tmpdir, "test_output.mp4")

        with mock.patch("pytubefix.__main__.YouTube", return_value=mock_yt):
            res_path = download_ump_as_mp4("https://www.youtube.com/watch?v=2lAe1cqCOXo", output_path=output_path)

        assert res_path == output_path
        assert mock_stream.is_sabr is True
        mock_stream.download.assert_called_once_with(filename=output_path, skip_existing=False)
