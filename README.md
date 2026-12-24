# pgn-dl

Download chess courses, lessons and studies as annotated PGN files, for
offline study or import into any chess GUI.

Supported sources:

- aimchess.com explore, checkmate patterns, tactical motifs, and quiz
- chessable.com courses
- chess.com courses, opening courses, and lessons
- chessendings.com theory, strategy, challenges, and guides
- chessmind.ai opening courses, positional puzzles, and endgame training
- chessreps.com opening courses
- chesstyle.net curriculum, opening courses, and concepts
- ignitechess.com endgame course and endgame drills
- lichess.org learn, practice, studies, and opening pages
- noctie.ai themes and opening books
- zetachess.com library lessons, brilliant-move puzzles from masters' games,
  principle lessons, the principles and traps dictionaries, and narrated games

pgn-dl only downloads content your account already has access to. It does not
bypass paywalls.

## Install

Requires Python 3.14+, [uv](https://docs.astral.sh/uv/), and Google Chrome.

```sh
uv sync --extra browser
uv run playwright install chrome   # skip if Chrome is already installed
```

## Usage

Sign in once per source that needs it:

```sh
uv run pgn-dl login chesscom
```

A browser window opens; sign in on the site and the session is saved. Lichess
is the exception: `login lichess` opens Lichess's authorization page in your
own browser, you click Authorize, and pgn-dl receives a token that lasts a
year. Only its opening pages and private studies need one.

Sessions and credentials live under `.profile/` in the current directory, so
run `login` and downloads from the same place, or set `PGN_DL_PROFILE` to a
fixed path. If a session expires, run `login` again.

Then download by URL:

```sh
uv run pgn-dl https://www.chess.com/courses/train/the-yaac-attack-stonewall-for-white-31827
```

or with the source subcommand, passing a URL, a bare id, or a slug:

```sh
uv run pgn-dl chesscom courses 6445752b-f404-4d8f-9397-4fb03f690d8e
uv run pgn-dl chesscom opening-courses caro-kann-defense-396427
uv run pgn-dl chessable courses 25098
uv run pgn-dl chessreps courses alapin-sicilian-repertoire-ilg8hms
uv run pgn-dl aimchess explore https://aimchess.com/explore/1
uv run pgn-dl chessendings theory lucena-position
uv run pgn-dl chessmind opening-courses alien-gambit
uv run pgn-dl chesstyle curriculum knight-forks
uv run pgn-dl ignitechess endgame-course opposition
uv run pgn-dl lichess practice BJy6fEDf
uv run pgn-dl lichess studies https://lichess.org/study/fE4k21MW
uv run pgn-dl lichess openings https://lichess.org/opening/London_System
```

ZetaChess's addresses never say what a page shows, so its commands take an
item's id or its English name as the app displays it, never a URL:

```sh
uv run pgn-dl zetachess endgame lucena
uv run pgn-dl zetachess traps "The Fried Liver Attack"
```

A run downloads a whole course, study, or puzzle set, but only one item of a
section such as Lichess Practice or IgniteChess's Endgame Course. To download
more, run a command once per target. For example, every public study of the
Lichess user thibault:

```sh
curl -s https://lichess.org/api/study/by/thibault | jq -r .id \
  | xargs -I{} uv run pgn-dl https://lichess.org/study/{}
```

`pgn-dl sources` lists every command and its URL patterns.

Options:

| Option                | Default  | Description                       |
| --------------------- | -------- | --------------------------------- |
| `--out PATH`          | `output` | Directory to write PGN files into |
| `-j, --concurrency N` | `2`      | Items fetched in parallel         |
| `--delay SECONDS`     | `0.4`    | Jittered pause between requests   |
| `--limit N`           | none     | Only fetch the first N items      |

Only chess.com and Lichess's opening pages need a browser for downloads (their
pages are served only to one). chess.com's runs headless on the saved session.
Lichess's opens a Chrome window, signed out, that stays open until the run
ends. The other sources use a browser only for `login` (chesstyle.net and
ignitechess.com need none) and download over plain HTTPS.

## Output

Files are organized by source, kind, and collection:

```
output/
└── chesscom/
    └── courses/
        └── <course-slug>/
            ├── all.pgn                # everything, concatenated in order
            ├── 01-<chapter-slug>/
            │   ├── 001-<lesson-slug>.pgn
            │   └── 002-<lesson-slug>.pgn
            └── 02-<chapter-slug>/
```

A chessreps course's `lines/` repeat what its repertoire already has as
variations, so they are not in `all.pgn`.

Author annotations are preserved where PGN can express them: commentary as
move comments, sidelines as variations, evaluation glyphs as NAGs, and board
arrows and highlights as `[%cal]` / `[%csl]` commands.

Re-running a command skips files that already exist, so an interrupted
download picks up where it left off.

## Adding a source

Subclass `Extractor` (see `src/pgn_dl/core/extractor.py`) and implement
`discover()` and `fetch()`. `src/pgn_dl/sources/chesscom/` is the worked
example. Sources talk to a `Fetcher` rather than HTTP directly, so the same
extractor works over plain HTTP or through a browser.

## Development

```sh
uv run pytest
uvx ruff check
uvx ty check
```

## License

Public domain, see [LICENSE](LICENSE).
