# -*- coding: utf-8 -*-
#
# test_podcastparser: Test Runner for the podcastparser (2012-12-29)
# Copyright (c) 2012, 2013, 2014, 2018, Thomas Perl <m@thp.io>
# Copyright (c) 2013, Stefan Kögl <stefan@skoegl.net>
#
# Permission to use, copy, modify, and/or distribute this software for any
# purpose with or without fee is hereby granted, provided that the above
# copyright notice and this permission notice appear in all copies.
#
# THE SOFTWARE IS PROVIDED "AS IS" AND THE AUTHOR DISCLAIMS ALL WARRANTIES WITH
# REGARD TO THIS SOFTWARE INCLUDING ALL IMPLIED WARRANTIES OF MERCHANTABILITY
# AND FITNESS. IN NO EVENT SHALL THE AUTHOR BE LIABLE FOR ANY SPECIAL, DIRECT,
# INDIRECT, OR CONSEQUENTIAL DAMAGES OR ANY DAMAGES WHATSOEVER RESULTING FROM
# LOSS OF USE, DATA OR PROFITS, WHETHER IN AN ACTION OF CONTRACT, NEGLIGENCE OR
# OTHER TORTIOUS ACTION, ARISING OUT OF OR IN CONNECTION WITH THE USE OR
# PERFORMANCE OF THIS SOFTWARE.
#


import os
import glob
import json
import io


import pytest
import podcastparser


# Canonical podcast namespace URI (Podcast Index 1.0)
PODCAST_NS = 'https://podcastindex.org/namespace/1.0'
# Legacy GitHub namespace URI (still supported for backwards compatibility)
PODCAST_NS_LEGACY = 'https://github.com/Podcastindex-org/podcast-namespace/blob/main/docs/1.0.md'


class TestPodcastparser:
    # test RSS parsing
    @pytest.mark.parametrize("rss_filename", glob.glob(os.path.join('tests', 'data', '*.rss')))
    def test_parse_rss(self, rss_filename):
        basename, _ = os.path.splitext(rss_filename)
        json_filename = basename + '.json'

        # read parameters to podcastparser.parse() from a separate file
        param_filename = basename + '.param.json'
        params = {}
        if os.path.exists(param_filename):
            params = json.load(open(param_filename))

        expected = json.load(open(json_filename))
        normalized_rss_filename = rss_filename
        if os.sep == '\\':
            normalized_rss_filename = normalized_rss_filename.replace(os.sep, '/')
        parsed = podcastparser.parse('file://' + normalized_rss_filename,
                                     open(rss_filename), **params)

        assert expected == parsed

    # --- podcast:guid tests ---

    @pytest.mark.parametrize("namespace_uri", [PODCAST_NS, PODCAST_NS_LEGACY])
    def test_podcast_guid_parsed(self, namespace_uri):
        """podcast:guid in <channel> is mapped to podcast_guid for both
        the canonical namespace URI and the legacy GitHub URI."""
        feed = f'''<rss xmlns:podcast="{namespace_uri}">
            <channel>
                <title>Test Podcast</title>
                <podcast:guid>917393e3-1b1e-5cef-ace4-edaa54e1f810</podcast:guid>
                <item>
                    <title>Episode 1</title>
                    <enclosure url="http://example.org/ep1.mp3"/>
                </item>
            </channel>
        </rss>'''
        result = podcastparser.parse('http://example.com/feed.rss', io.StringIO(feed))
        assert result.get('podcast_guid') == '917393e3-1b1e-5cef-ace4-edaa54e1f810'

    def test_podcast_guid_absent(self):
        """If podcast:guid is missing, podcast_guid must not appear in the result."""
        feed = '''<rss>
            <channel>
                <title>Test Podcast</title>
                <item>
                    <title>Episode 1</title>
                    <enclosure url="http://example.org/ep1.mp3"/>
                </item>
            </channel>
        </rss>'''
        result = podcastparser.parse('http://example.com/feed.rss', io.StringIO(feed))
        assert 'podcast_guid' not in result

    def test_podcast_guid_whitespace_stripped(self):
        """Surrounding whitespace in podcast:guid is stripped."""
        feed = f'''<rss xmlns:podcast="{PODCAST_NS}">
            <channel>
                <title>Test Podcast</title>
                <podcast:guid>  917393e3-1b1e-5cef-ace4-edaa54e1f810  </podcast:guid>
                <item>
                    <title>Episode 1</title>
                    <enclosure url="http://example.org/ep1.mp3"/>
                </item>
            </channel>
        </rss>'''
        result = podcastparser.parse('http://example.com/feed.rss', io.StringIO(feed))
        assert result.get('podcast_guid') == '917393e3-1b1e-5cef-ace4-edaa54e1f810'

    # --- podcast namespace URI recognition tests ---

    def test_canonical_podcast_namespace_recognized(self):
        """The canonical https://podcastindex.org/namespace/1.0 URI is recognized."""
        feed = f'''<rss xmlns:podcast="{PODCAST_NS}">
            <channel>
                <title>Test Podcast</title>
                <podcast:locked>no</podcast:locked>
                <item>
                    <title>Episode 1</title>
                    <enclosure url="http://example.org/ep1.mp3"/>
                </item>
            </channel>
        </rss>'''
        result = podcastparser.parse('http://example.com/feed.rss', io.StringIO(feed))
        # podcast:locked -> import_prohibited = False
        assert result.get('import_prohibited') is False

    def test_legacy_podcast_namespace_still_recognized(self):
        """The legacy GitHub namespace URI continues to work after adding the canonical one."""
        feed = f'''<rss xmlns:podcast="{PODCAST_NS_LEGACY}">
            <channel>
                <title>Test Podcast</title>
                <podcast:locked>yes</podcast:locked>
                <item>
                    <title>Episode 1</title>
                    <enclosure url="http://example.org/ep1.mp3"/>
                </item>
            </channel>
        </rss>'''
        result = podcastparser.parse('http://example.com/feed.rss', io.StringIO(feed))
        assert result.get('import_prohibited') is True

    # test invalid roots
    feeds = [
        '<html><body/></html>',
        '<foo xmlns="http://example.com/foo.xml"><bar/></foo>',
        '<baz:foo xmlns:baz="http://example.com/baz.xml"><baz:bar/></baz:foo>',
    ]
    @pytest.mark.parametrize("feed", feeds)
    def test_fail_parse(self, feed):
        with pytest.raises(podcastparser.FeedParseError):
            podcastparser.parse('file://example.com/feed.xml', io.StringIO(feed))
