# Scripture sources

The four datasets use the 66 books shared by these editions. The importer reads the verse-per-line text files distributed by eBible.org. The links below identify the edition and the downloadable archive.

| Translation | Source | Verses |
| --- | --- | ---: |
| [King James Version](https://ebible.org/eng-kjv/copyright.htm) | [eng-kjv](https://ebible.org/Scriptures/eng-kjv_vpl.zip) | 31,102 |
| [American Standard Version, 1901](https://ebible.org/eng-asv/copyright.htm) | [eng-asv](https://ebible.org/Scriptures/eng-asv_vpl.zip) | 31,086 |
| [World English Bible Classic](https://ebible.org/eng-web/copyright.htm) | [eng-web](https://ebible.org/Scriptures/eng-web_vpl.zip) | 31,098 |
| [Holy Bible, Berean Standard Bible (BSB)](https://ebible.org/engbsb/copyright.htm) | [engbsb](https://ebible.org/Scriptures/engbsb_vpl.zip) | 31,086 |

The archive links can change over time. The importer pins the SHA-256 digest of each extracted text file. The site manifest and provenance page record checksums of the converted datasets.

## Translation differences

WEB places the closing passage of Romans at 14:24–26. The other three editions use 16:25–27. The comparison table links between these locations in both directions.

The source editions omit some verse numbers from their main text. ASV and BSB each omit 16, and WEB omits four. The 36 corresponding entries in the cross-reference file have a null target and an explanation. The build checks the exact list in [check_datasets.py](scripts/check_datasets.py) and fails on unexpected gaps or incorrect links.
