# Security policy

## Reporting a problem
Please report security problems privately, not in a public issue. Use **Security > Report a vulnerability** on this repository's GitHub page (private vulnerability reporting). Include the version, what you did and what happened.

You can expect a first reply within about a week. Nikasham is maintained by one person, so please be patient.

## What counts
- A report or log that shows raw personal-data values that should have been hidden.
- Code execution or file access from a crafted data file, rule file, policy pack or metadata file.
- A problem in the published package or its release pipeline.

## Supported versions
The latest release on PyPI gets fixes. Older versions do not.

## Good to know
Nikasham reads files you point it at and writes report files where you tell it. Treat rule, policy-pack and metadata YAML files from others like code you are about to run: read them first.
