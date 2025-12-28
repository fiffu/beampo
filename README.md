## beampo.py

`beampo` = 'bean' (from the Japanese term 豆本 for miniature books, literally 'bean book') + 'imposition' (arranging pages of a book for printing)

Beampo is a script for preparing pages from a PDF file for printing on A4-size paper.

## Usage:

```sh
pip install pypdf
python3 beampo.py -i input.pdf -o output.pdf
```

You can generate a PDF file for debugging the layout this way:

```sh
pip install reportlab
python3 debugpdf.py

python3 beampo.py -i debug_test.pdf -o debug_output.pdf
```

## Layout & binding

The pages will be laid out on a 4x4 grid in the same orientation as the paper.
Letterboxing is used to pad out different aspect ratios to match A4 dimensions.
The layout does not account for folding creep.

The output PDF is intended for double-side printing.
After printing, fold each sheet of paper 4 times to form a 32-page signature.
If the input has more than 32 pages, multiple signatures will need to be folded and bound.

Flyleaves are left on the final signature, to be removed before binding.
Ideally, keep the total input page count close to a multiple of 32.


