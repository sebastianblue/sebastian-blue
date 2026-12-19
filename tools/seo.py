#!/usr/bin/env python3
"""Search and share metadata for the static site.

Runs on the built pages in site/ and can be run again safely:
  python3 tools/seo.py

It sets each page's title, description, canonical URL, share card
(Open Graph / Twitter), structured data, robots rules and image alt
text, and writes site/sitemap.xml and site/robots.txt.

BASE is the address the site will live at. Change it if the domain changes.
"""
import html, json, os, re, datetime

BASE = 'https://sebastian.blue'
SITE = os.path.join(os.path.dirname(os.path.abspath(__file__)), '..', 'site')
NAME = 'Sebastian Blue Hochman'

# uri -> (title, description, index?)
PAGES = {
    'home': ('Sebastian Blue Hochman | Composer, Sound Designer, Musician & Designer',
             'Sebastian Blue Hochman is a composer, sound designer, keyboardist and designer '
             'in Los Angeles and Palo Alto: musical theater, sound design for plays, bands, '
             'film, game design, posters and writing.', True),
    'music': ('Music | Sebastian Blue Hochman',
              'Bands, records and compositions by Sebastian Blue Hochman: keys in Biiig, '
              'General Consumption, Lavender Love Lounge and more, plus the albums '
              'Full Fathom Five and This Is Not Chaos.', True),
    'sound': ('Sound Design & Composition | Sebastian Blue Hochman',
              'Sound design and composition reels by Sebastian Blue Hochman, with clips '
              'from Hamlet, Witch, Three States of Matter, Exorcism and more at Stanford theaters.', True),
    'musicals': ('Musical Theater | Sebastian Blue Hochman',
                 'Original musicals by Sebastian Blue Hochman: Port-Pourri, an immersive play '
                 'with live samba-inspired music, Huppet, a puppet musical, and Full Fathom Five Live!', True),
    'theater': ('Theater | Sebastian Blue Hochman',
                'Sebastian Blue Hochman in the theater: composer for Gaieties at Stanford, '
                'writer and director of Full Fathom Five Live!, co-writer of Huppet, and sound designer.', True),
    'theater1': ('Improv & Acting | Sebastian Blue Hochman',
                 'Sebastian Blue Hochman as a performer: eight years of improvised theater, '
                 'Artistic Director for improvised musicals with the Stanford Improvisors, '
                 'and scripted roles.', True),
    'huppet': ('Huppet: A New Original Musical | Sebastian Blue Hochman',
               'Huppet is an original puppet musical by Lana Tleimat and Sebastian Blue Hochman '
               'about Lisa, half human and half puppet, finding where she fits in. Listen, '
               'watch the video and see photos.', True),
    'huppet-info': ('About Huppet | Sebastian Blue Hochman',
                    'About Huppet, the original puppet musical by Stanford students Lana Tleimat '
                    'and Sebastian Blue Hochman: a musical comedy about belonging, diaspora and '
                    'mixed identity.', True),
    'huppet-photos': ('Huppet Photos & Sizzle Reel | Sebastian Blue Hochman',
                      'Photos and the sizzle reel from the 2024 Stanford workshop of Huppet, '
                      'a new puppet musical by Lana Tleimat and Sebastian Blue Hochman.', True),
    'huppet-reading': ('Huppet NYC Reading | Sebastian Blue Hochman',
                       'Huppet, a new puppet musical by Lana Tleimat and Sebastian Blue Hochman, '
                       'directed by Chloe Chow: reading in New York City, December 9, 2024.', True),
    'huppet-2-info': ('Huppet Reading Info | Sebastian Blue Hochman',
                      'About the New York reading of Huppet: Lisa, half puppet and half human, '
                      'travels to Puppetland, her father\'s homeland.', True),
    'film': ('Film | Sebastian Blue Hochman',
             'Short films and music videos directed, edited and scored by Sebastian Blue Hochman, '
             'including The Box, Hello Goodbye, Hot Tub Fever and Ma Mére.', True),
    'games': ('Game Design | Sebastian Blue Hochman',
              'Games by Sebastian Blue Hochman: Giant Steps, a narrative point-and-click game '
              'about a young sax player in New York, plus the card games Battle of the Bands and Heartland.', True),
    'posters': ('Posters & Graphic Design | Sebastian Blue Hochman',
                'Posters and graphic design by Sebastian Blue Hochman for concerts, open mics, '
                'trivia nights and bands at The Arbor and around Stanford.', True),
    'web': ('Web Design | Sebastian Blue Hochman',
            'Websites and brand identities designed by Sebastian Blue Hochman: Bella Venice, '
            'The Chocolate Project, The Lighthouse Initiative and Mint Magazine.', True),
    'press': ('Press | Sebastian Blue Hochman',
              'Press about Sebastian Blue Hochman: Edinburgh Fringe reviews of Book of Dew and '
              'Thorn and Petal Stick, Stanford Daily reviews, the TABLEWORK podcast, Palo Alto Online, '
              'and the Argonaut cover story on his Tempest concept album.', True),
    'contact': ('Contact | Sebastian Blue Hochman',
                'Get in touch with Sebastian Blue Hochman by email, Instagram or LinkedIn.', True),
    # Old drafts and one-off pages: still online, kept out of search.
    'home-old': ('Sebastian Blue Hochman (old home page)', '', False),
    '48h': ('The 48 Hour Musical | Sebastian Blue Hochman',
            'An original musical written, composed, rehearsed and performed within 48 hours.', False),
    '48h-2': ('The 48 Hour Musical, Year 2 | Sebastian Blue Hochman', '', False),
    'dice': ('Dice | Sebastian Blue Hochman', '', False),
    'cienmil': ('Cien Mil | Sebastian Blue Hochman', '', False),
    'port-pourri-pitch': ('Port-Pourri Pitch | Sebastian Blue Hochman', '', False),
}

ALT_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), 'alt-text.json')

SAME_AS = [
    'https://www.instagram.com/sebastianblu.e/',
    'https://www.linkedin.com/in/sebastian-hochman-0264831a6/',
    'https://www.youtube.com/@sebastianblue',
    'https://soundcloud.com/sebastian-blue-611638831',
    'https://songwhip.com/sebastianblue',
    'https://sebastianblue.itch.io/',
    'https://stanforddaily.com/author/shochman/',
]

START, END = '<!-- seo:start -->', '<!-- seo:end -->'


def page_url(uri):
    return BASE + '/' if uri == 'home' else f'{BASE}/{uri}/'


def jsonld(uri, title, desc):
    person = {
        '@type': 'Person', '@id': BASE + '/#person', 'name': NAME,
        'alternateName': ['Sebastian Blue', 'Sebastian Hochman'],
        'url': BASE + '/',
        'jobTitle': 'Composer, sound designer, musician and designer',
        'homeLocation': [{'@type': 'Place', 'name': 'Los Angeles, CA'},
                         {'@type': 'Place', 'name': 'Palo Alto, CA'}],
        'affiliation': {'@type': 'CollegeOrUniversity', 'name': 'Stanford University'},
        'knowsAbout': ['Musical theater', 'Sound design', 'Composition', 'Keyboards',
                       'Graphic design', 'Web design', 'Film', 'Game design'],
        'sameAs': SAME_AS,
    }
    graph = [
        {'@type': 'WebSite', '@id': BASE + '/#website', 'url': BASE + '/',
         'name': 'Sebastian Blue', 'publisher': {'@id': BASE + '/#person'}},
        {'@type': 'ProfilePage' if uri == 'home' else 'WebPage', '@id': page_url(uri),
         'url': page_url(uri), 'name': title, 'description': desc,
         'isPartOf': {'@id': BASE + '/#website'},
         ('mainEntity' if uri == 'home' else 'about'): {'@id': BASE + '/#person'}},
    ]
    if uri == 'home':
        graph.append(person)
    if uri.startswith('huppet'):
        graph.append({'@type': 'CreativeWork', '@id': BASE + '/huppet/#work', 'name': 'Huppet',
                      'genre': 'Musical', 'url': BASE + '/huppet/',
                      'description': 'An original puppet musical about belonging, diaspora and mixed identity.',
                      'author': [{'@type': 'Person', 'name': 'Lana Tleimat'}, {'@id': BASE + '/#person'}]})
    if uri == 'games':
        graph.append({'@type': 'VideoGame', 'name': 'Giant Steps', 'genre': 'Point-and-click adventure',
                      'url': 'https://sebastianblue.itch.io/giant-steps-v2-p4',
                      'author': {'@id': BASE + '/#person'}})
    if uri != 'home':
        graph.append({'@type': 'Person', '@id': BASE + '/#person', 'name': NAME, 'url': BASE + '/'})
    return json.dumps({'@context': 'https://schema.org', '@graph': graph}, ensure_ascii=False)


def process(path, uri, alts):
    s = open(path, encoding='utf-8').read()
    title, desc, index = PAGES.get(uri, (f'{uri} | {NAME}', '', False))
    url = page_url(uri)

    # drop what Readymag (or an earlier run) put there
    s = re.sub(re.escape(START) + r'[\s\S]*?' + re.escape(END) + r'\n?', '', s)
    og_img = re.search(r'<meta content="([^"]+)" property="og:image">', s)
    og_img = og_img.group(1) if og_img else 'assets/img/favicon.png'
    s = re.sub(r'<meta[^>]+(property="og:[^"]+"|name="twitter:[^"]+"|name="description")[^>]*>\n?', '', s)
    s = re.sub(r'<title>[^<]*</title>', f'<title>{html.escape(title)}</title>', s, count=1)

    img_abs = BASE + '/' + re.sub(r'^(\.\./)+', '', og_img)
    e = html.escape
    tags = [START]
    if desc:
        tags.append(f'<meta name="description" content="{e(desc)}">')
    tags.append(f'<meta name="robots" content="{"index,follow,max-image-preview:large" if index else "noindex,follow"}">')
    tags.append(f'<link rel="canonical" href="{url}">')
    tags += [
        '<meta property="og:type" content="website">',
        '<meta property="og:site_name" content="Sebastian Blue">',
        '<meta property="og:locale" content="en_US">',
        f'<meta property="og:title" content="{e(title)}">',
        f'<meta property="og:url" content="{url}">',
        f'<meta property="og:image" content="{img_abs}">',
        f'<meta property="og:image:alt" content="{e(title)}">',
        '<meta name="twitter:card" content="summary_large_image">',
        f'<meta name="twitter:title" content="{e(title)}">',
        f'<meta name="twitter:image" content="{img_abs}">',
        f'<meta name="author" content="{NAME}">',
        '<meta name="theme-color" content="#ffd000">',
    ]
    if desc:
        tags += [f'<meta property="og:description" content="{e(desc)}">',
                 f'<meta name="twitter:description" content="{e(desc)}">']
    tags.append(f'<script type="application/ld+json">{jsonld(uri, title, desc)}</script>')
    tags.append(END)
    s = s.replace('</title>', '</title>\n' + '\n'.join(tags), 1)

    # alt text: fill in images that have none, keyed by file name
    def fix_img(m):
        tag = m.group(0)
        src = re.search(r'src="([^"]+)"', tag)
        if not src:
            return tag
        alt = alts.get(os.path.basename(src.group(1)))
        if alt is None:
            return tag if ' alt=' in tag else tag.replace('<img', '<img alt=""', 1)
        tag = re.sub(r'\salt="[^"]*"', '', tag)
        return tag.replace('<img', f'<img alt="{e(alt)}"', 1)
    s = re.sub(r'<img\b[^>]*>', fix_img, s)

    open(path, 'w', encoding='utf-8').write(s)
    return url, index


def main():
    alts = json.load(open(ALT_FILE, encoding='utf-8')) if os.path.exists(ALT_FILE) else {}
    urls = []
    for root, _, files in os.walk(SITE):
        if 'index.html' not in files or '/assets' in root:
            continue
        rel = os.path.relpath(root, SITE)
        uri = 'home' if rel == '.' else rel
        url, index = process(os.path.join(root, 'index.html'), uri, alts)
        if index:
            mtime = os.path.getmtime(os.path.join(root, 'index.html'))
            urls.append((url, datetime.date.fromtimestamp(mtime).isoformat(), uri))
    urls.sort(key=lambda u: (u[2] != 'home', u[0]))
    with open(os.path.join(SITE, 'sitemap.xml'), 'w') as f:
        f.write('<?xml version="1.0" encoding="UTF-8"?>\n'
                '<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">\n')
        for url, lastmod, uri in urls:
            pr = '1.0' if uri == 'home' else '0.8'
            f.write(f'  <url><loc>{url}</loc><lastmod>{lastmod}</lastmod><priority>{pr}</priority></url>\n')
        f.write('</urlset>\n')
    with open(os.path.join(SITE, 'robots.txt'), 'w') as f:
        f.write(f'User-agent: *\nAllow: /\n\nSitemap: {BASE}/sitemap.xml\n')
    print(f'{len(urls)} pages in sitemap')


if __name__ == '__main__':
    main()
