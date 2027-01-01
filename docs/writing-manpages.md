# Writing manual pages

`pub` accepts both mdoc (preferred for new pages) and traditional man
sources.  A page's filename determines its canonical name and section:
`name.section`, optionally compressed with `.gz`, `.bz2`, or `.xz`.

## Create a starter page

    ./scripts/pub new mycall 2 --dir ./my-manuals/man2
    ./scripts/pub check ./my-manuals/man2/mycall.2

`new` writes an mdoc template for sections 2 and 3 (and a generic template for
other sections).  It validates the template with mandoc and uses exclusive
creation, so it never overwrites an existing file.  The template starts with
a copyright line and an `SPDX-License-Identifier: MIT` header for you to
review or replace with your chosen license.  Names and sections are validated;
sections include `1`-`9`, `3p`, `3type`, `3const`, and `3head`.

Every page you want published must keep a recognized copyright/license block
in its leading comments, for example:

    .\" Copyright 2027, Your Name
    .\" SPDX-License-Identifier: MIT

Without a recognized verified license the page is stored but excluded from
rendered pages, search, and `/source/`.

## mdoc example

    .Dd January 1, 2027
    .Dt MYCALL 2
    .Os TestOS 1.0
    .Sh NAME
    .Nm mycall
    .Nm mycall_alias
    .Nd do something useful
    .Sh SYNOPSIS
    .In unistd.h
    .Ft int
    .Fn mycall "int fd" "void *buf" "size_t count"
    .Sh DESCRIPTION
    The
    .Fn mycall
    system call performs an operation.  See
    .Xr read 2
    and
    .Xr missing 9 .
    .Sh EXAMPLES
    .Bd -literal -offset indent
    #include <unistd.h>
    int rc = mycall(fd, buf, sizeof(buf));
    .Ed
    .Sh ERRORS
    .Bl -tag -width Er
    .It Bq Er EINVAL
    An argument is invalid.
    .El
    .Sh SEE ALSO
    .Xr read 2

The `.Nm` lines in the `NAME` section define aliases.  The first `.Nd` line
provides the description used in indexes and search.  `.Dt` and `.TH`
metadata, `.Dd` date, `.Os`, `.Sh` headings, `.In` headers, `.Ft` types,
`.Fn` functions, `.Vt` variables/types, `.Dv` constants, and `.Xr` references
are extracted into searchable metadata.

## Traditional man example

    .TH PRINTF 3 "January 1, 2027" "TestOS 1.0" "Library Functions Manual"
    .SH NAME
    printf, fprintf \- formatted output conversion
    .SH SYNOPSIS
    .nf
    #include <stdio.h>
    int printf(const char *format, ...);
    .fi
    .SH DESCRIPTION
    The
    .B printf
    function writes output.  See
    .BR memcpy (3).
    .SH EXAMPLES
    .nf
    printf("%d", 42);
    .fi

The `NAME` section uses `name, alias \- description`.  Reference macros such
as `.BR name (sec)` are recognized when the referenced page exists locally.

## Local links and validation

- `.Xr name section` references become local links only when `name(section)`
  resolves to an imported canonical page or alias.  Missing targets stay
  plain text with no fake link.
- Local `.Xr`/reference targets populate the page's "Related pages" list.
- Preserve copyright, author, history, OS, and date information in the normal
  man macros; `pub` keeps the rendered text and head/foot metadata.
- Run `./scripts/pub check FILE` before importing.  ERROR diagnostics fail;
  warnings/style notes are reported and recorded.
- Never put executable commands or secrets in manual sources; mandoc treats
  them as documentation text only, and `pub` never executes manual content.

## Validate and publish

    ./scripts/pub check ./my-manuals/man2/mycall.2
    ./scripts/pub import ./my-manuals --name local \
        --redistribution verified \
        --redistribution-summary "Reviewed source licenses and headers"
    ./scripts/pub build

See [collections.md](collections.md) for licensing gates, compression,
symlink, redirect, and collision behavior.
