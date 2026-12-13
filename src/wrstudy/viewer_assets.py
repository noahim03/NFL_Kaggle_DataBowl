"""Offline UI assets and optional, pre-matched links to NFL portraits."""

# Source: nflverse players release documented in data/external/nflverse/manifest.json.
# Only exact player ID, normalized name and birth date matches are included.
PORTRAIT_PREFIX = 'https://static.www.nfl.com/image/upload/f_auto,q_auto/league/'
PORTRAIT_IDS = {
    55884: 'yx1xjrupbqdknnjaq4a6',
    55885: 'lyvsrjh4mjb4dqwp6shm',
    55887: 'ty8e8iasniuuhto6qfdx',
    55904: 'u2b8s2s0ix5hntyg3eog',
    55915: 'uhb95fij1uo92ymqxpmg',
    55920: 'qhkbqrydjeur8zvrrmfl',
    55928: 'zbdjtph5xplbf4yocz0l',
    55934: 'nwfuoyhr6o2urgwox2nb',
    55938: 'fqgvjckxe03pr4eup6m7',
    55939: 'lthk2v1lyrx3aqbmtljg',
    55959: 'hm2b9z4zujjmbiyldh8n',
    55965: 'hazzk3hrcequzosdgzgv',
    55990: 'ykmeihbr6903smvblzgc',
    55998: 'lmtqp0nnsglmo6ypp1ec',
    56015: 'htymyxoyw1hh52zoo3lb',
    56042: 'ipy6qw7hdygdfc8k86ba',
    56052: 'afjemks6p7md28t57f0g',
    56056: 'tmzirfo4art498htxjku',
    56060: 'ctnvhmwcin0vif2gunca',
    56070: 'ozdgoi4ync5i38s1fpb7',
    56071: 'xhrvbt81iohroyftuyj2',
    56075: 'm3fpxawsccoqsajtqlec',
    56084: 'x5jwwdjpwiwe5sdtjzsd',
    56109: 'xeg0tvg6klf0afgddkq6',
    56118: 'oc0bqykntgi6uiczr7zc',
    56121: 'ytrkyhuvudbeuc90zuok',
    56220: 'gtvkkadrxfzlj1qxshhx',
    56239: 'gudtx0xooxkdfyprz0ma',
    56248: 'lxmpoub3eslnvevtpoqf',
    56361: 't19n4wsw2pmqindq91rt',
    56371: 'tyeurxogjwypfscbewy3',
    56471: 'esyfp5hwdtepk2ypsru4',
    56541: 'clvmliknnulpmcoofvik',
    57130: 'kqxetflykjn9clz04k68',
    57144: 'plnekkriys4cm11rnxwl',
    57152: 'rrv2qhkjqagb8ibzwakv',
    57153: 'yoyxkitrdqbkhyqncy5p',
    57154: 'garesglkqop2fvgc5bgh',
    57155: 'q2sk7yforrkiusvruo1o',
    57173: 'hwwacoa3pqapd7pgahfx',
    57201: 't8hbhbctckogm9aod0ea',
    57205: 'xuhjoscmhmmsutbvfmrs',
    57213: 's8tlj5wsi6cq8kjhp06v',
    57221: 'xtxiwlkniuldrqg65n3q',
    57223: 'wgfbgxjntyqzojpizgaj',
    57231: 'wlbxcwbm2byh2lnfhlam',
    57234: 'x3x3k5ispk44ms0f7vrv',
    57256: 'uarciagmnzmyzs102dv6',
    57263: 'ewbv5owedaf1ixcfaidy',
    57277: 'byihyhwwpltzyetas85a',
    57291: 'xrnofsp49lxns92uu49r',
    57302: 'f4oqjj2aez3lnnt2wego',
    57304: 'uainpdjrwkwk9zjdxpem',
    57305: 'azz7slr16byvcvbnaifa',
    57336: 'tqwq3cgpqu7j9hzoyicx',
    57345: 'upu2vor6vg1wma5jpfqi',
    57355: 'qt1phcijlgeilrf4zpef',
    57361: 'homslu3sftjfqqnrcmt5',
    57373: 'axeeamb8miomsn79q663',
    57565: 'ropm1zstod6hzfazgmcl',
    57606: 'yynz8rxen6tsvhojggiv',
    57660: 'zix8jyjgqn57rduq4frc',
    57824: 'f60l6jegh70tolyxlipd',
    58239: 'peviul8sbevk4dtklvpg',
    58244: 'iyuwdz7pbowdkwzq2tg5',
    58263: 'feplgtl0x1svqen9szwv',
    58274: 'd31ahhl7yt97gu8iei8v',
    58275: 'ducfhbiy2a8loytcjymn',
    58279: 'n91hznzkfpftxhqt1qd9',
    58284: 'ysyfwwvlkop9rd3lbck9',
    58307: 'gylfmv9ivsu0rsc1g5uo',
    58308: 'jcxkarajirurpxlxl1rj',
    58313: 'hlxztd3lpjaxtzojuxwh',
    58315: 'asywvwrn6zhlidxothqn',
    58333: 'fa5ufxqxs3hzioih3cfb',
    58338: 'sqrid1hnmwqymcp2vxfx',
    58341: 'xozpynzjbuorn6ixdjh3',
    58343: 'agcwewjrj4dfssqkzksp',
    58363: 'xhhzgylwh0ptvpaghnuu',
    58408: 't6cyhtqoihm88xppswud',
    58413: 'dttuoifnv9p4fjiydqta',
    58440: 'ajbnpagviw0glrhf5a2e',
    58443: 'sgtcxvsg5m0s6rdizjfb',
    58447: 'cehkowkvb4aujslmppbj',
    58449: 'ccplcgivzomevih1erpl',
    58494: 'l80rtdlqxh3jzyagnexd',
    58734: 'hkw32xqnimm6dvx2qfvl',
    58751: 'lnncmzqomxihtw73wasv',
    58883: 'mijumyvz5ifhbq2xzlx6',
    58901: 'sg0t3s0irndtl7zeodfk',
    58968: 'f8aoygwmzxztmfrmo8tc',
    58997: 'ygbtjkrm5ie8xginvuaq',
    59004: 'kpmodyntguke9pmvxeyw',
    59278: 'pmbagsijcdb8hxdnwovq',
}

# Lucide 0.577.0 SVG icon paths.
ICON_PATHS = {
    'route': '<circle cx="6" cy="19" r="3"/><path d="M9 19h8.5a3.5 3.5 0 0 0 0-7h-11a3.5 3.5 0 0 1 0-7H15"/><circle cx="18" cy="5" r="3"/>',
    'play': '<path d="M5 5a2 2 0 0 1 3.008-1.728l11.997 6.998a2 2 0 0 1 .003 3.458l-12 7A2 2 0 0 1 5 19z"/>',
    'pause': '<rect x="14" y="3" width="5" height="18" rx="1"/><rect x="5" y="3" width="5" height="18" rx="1"/>',
    'rotate-ccw': '<path d="M3 12a9 9 0 1 0 9-9 9.75 9.75 0 0 0-6.74 2.74L3 8"/><path d="M3 3v5h5"/>',
    'columns-2': '<rect width="18" height="18" x="3" y="3" rx="2"/><path d="M12 3v18"/>',
    'layers': '<path d="M12.83 2.18a2 2 0 0 0-1.66 0L2.6 6.08a1 1 0 0 0 0 1.83l8.58 3.91a2 2 0 0 0 1.66 0l8.58-3.9a1 1 0 0 0 0-1.83z"/><path d="M2 12a1 1 0 0 0 .58.91l8.6 3.91a2 2 0 0 0 1.65 0l8.58-3.9A1 1 0 0 0 22 12"/><path d="M2 17a1 1 0 0 0 .58.91l8.6 3.91a2 2 0 0 0 1.65 0l8.58-3.9A1 1 0 0 0 22 17"/>',
    'chevron-down': '<path d="m6 9 6 6 6-6"/>',
    'info': '<circle cx="12" cy="12" r="10"/><path d="M12 16v-4"/><path d="M12 8h.01"/>',
    'lightbulb': '<path d="M15 14c.2-1 .7-1.7 1.5-2.5 1-.9 1.5-2.2 1.5-3.5A6 6 0 0 0 6 8c0 1 .2 2.2 1.5 3.5.7.7 1.3 1.5 1.5 2.5"/><path d="M9 18h6"/><path d="M10 22h4"/>',
    'crosshair': '<circle cx="12" cy="12" r="10"/><line x1="22" x2="18" y1="12" y2="12"/><line x1="6" x2="2" y1="12" y2="12"/><line x1="12" x2="12" y1="6" y2="2"/><line x1="12" x2="12" y1="22" y2="18"/>',
    'book-open': '<path d="M12 7v14"/><path d="M3 18a1 1 0 0 1-1-1V4a1 1 0 0 1 1-1h5a4 4 0 0 1 4 4 4 4 0 0 1 4-4h5a1 1 0 0 1 1 1v13a1 1 0 0 1-1 1h-6a3 3 0 0 0-3 3 3 3 0 0 0-3-3z"/>',
}

# Geist 1.4.2 variable sans font, embedded to support offline viewing.
GEIST_WOFF2 = (
    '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'
    'F+tUl+++80CuCAAA'
)

LICENSE_NOTICES = """
Copyright (c) 2023 Vercel, in collaboration with basement.studio

This Font Software is licensed under the SIL Open Font License, Version 1.1.
This license is copied below, and is also available with a FAQ at:
http://scripts.sil.org/OFL

-----------------------------------------------------------
SIL OPEN FONT LICENSE Version 1.1 - 26 February 2007
-----------------------------------------------------------

PREAMBLE
The goals of the Open Font License (OFL) are to stimulate worldwide
development of collaborative font projects, to support the font creation
efforts of academic and linguistic communities, and to provide a free and
open framework in which fonts may be shared and improved in partnership
with others.

The OFL allows the licensed fonts to be used, studied, modified and
redistributed freely as long as they are not sold by themselves. The
fonts, including any derivative works, can be bundled, embedded,
redistributed and/or sold with any software provided that any reserved
names are not used by derivative works. The fonts and derivatives,
however, cannot be released under any other type of license. The
requirement for fonts to remain under this license does not apply
to any document created using the fonts or their derivatives.

DEFINITIONS
"Font Software" refers to the set of files released by the Copyright
Holder(s) under this license and clearly marked as such. This may
include source files, build scripts and documentation.

"Reserved Font Name" refers to any names specified as such after the
copyright statement(s).

"Original Version" refers to the collection of Font Software components as
distributed by the Copyright Holder(s).

"Modified Version" refers to any derivative made by adding to, deleting,
or substituting -- in part or in whole -- any of the components of the
Original Version, by changing formats or by porting the Font Software to a
new environment.

"Author" refers to any designer, engineer, programmer, technical
writer or other person who contributed to the Font Software.

PERMISSION AND CONDITIONS
Permission is hereby granted, free of charge, to any person obtaining
a copy of the Font Software, to use, study, copy, merge, embed, modify,
redistribute, and sell modified and unmodified copies of the Font
Software, subject to the following conditions:

1) Neither the Font Software nor any of its individual components,
in Original or Modified Versions, may be sold by itself.

2) Original or Modified Versions of the Font Software may be bundled,
redistributed and/or sold with any software, provided that each copy
contains the above copyright notice and this license. These can be
included either as stand-alone text files, human-readable headers or
in the appropriate machine-readable metadata fields within text or
binary files as long as those fields can be easily viewed by the user.

3) No Modified Version of the Font Software may use the Reserved Font
Name(s) unless explicit written permission is granted by the corresponding
Copyright Holder. This restriction only applies to the primary font name as
presented to the users.

4) The name(s) of the Copyright Holder(s) or the Author(s) of the Font
Software shall not be used to promote, endorse or advertise any
Modified Version, except to acknowledge the contribution(s) of the
Copyright Holder(s) and the Author(s) or with their explicit written
permission.

5) The Font Software, modified or unmodified, in part or in whole,
must be distributed entirely under this license, and must not be
distributed under any other license. The requirement for fonts to
remain under this license does not apply to any document created
using the Font Software.

TERMINATION
This license becomes null and void if any of the above conditions are
not met.

DISCLAIMER
THE FONT SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND,
EXPRESS OR IMPLIED, INCLUDING BUT NOT LIMITED TO ANY WARRANTIES OF
MERCHANTABILITY, FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT
OF COPYRIGHT, PATENT, TRADEMARK, OR OTHER RIGHT. IN NO EVENT SHALL THE
COPYRIGHT HOLDER BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER LIABILITY,
INCLUDING ANY GENERAL, SPECIAL, INDIRECT, INCIDENTAL, OR CONSEQUENTIAL
DAMAGES, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING
FROM, OUT OF THE USE OR INABILITY TO USE THE FONT SOFTWARE OR FROM
OTHER DEALINGS IN THE FONT SOFTWARE.

ISC License

Copyright (c) for portions of Lucide are held by Cole Bemis 2013-2026 as part of Feather (MIT). All other copyright (c) for Lucide are held by Lucide Contributors 2026.

Permission to use, copy, modify, and/or distribute this software for any
purpose with or without fee is hereby granted, provided that the above
copyright notice and this permission notice appear in all copies.

THE SOFTWARE IS PROVIDED "AS IS" AND THE AUTHOR DISCLAIMS ALL WARRANTIES
WITH REGARD TO THIS SOFTWARE INCLUDING ALL IMPLIED WARRANTIES OF
MERCHANTABILITY AND FITNESS. IN NO EVENT SHALL THE AUTHOR BE LIABLE FOR
ANY SPECIAL, DIRECT, INDIRECT, OR CONSEQUENTIAL DAMAGES OR ANY DAMAGES
WHATSOEVER RESULTING FROM LOSS OF USE, DATA OR PROFITS, WHETHER IN AN
ACTION OF CONTRACT, NEGLIGENCE OR OTHER TORTIOUS ACTION, ARISING OUT OF
OR IN CONNECTION WITH THE USE OR PERFORMANCE OF THIS SOFTWARE.

---

The MIT License (MIT) (for portions derived from Feather)

Copyright (c) 2013-2026 Cole Bemis

Permission is hereby granted, free of charge, to any person obtaining a copy
of this software and associated documentation files (the "Software"), to deal
in the Software without restriction, including without limitation the rights
to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
copies of the Software, and to permit persons to whom the Software is
furnished to do so, subject to the following conditions:

The above copyright notice and this permission notice shall be included in all
copies or substantial portions of the Software.

THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
SOFTWARE.
"""
