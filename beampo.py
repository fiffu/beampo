from argparse import ArgumentParser
from collections import defaultdict
from dataclasses import dataclass
from math import ceil
from pathlib import Path

from pypdf import PdfReader, PdfWriter, PageObject, Transformation

A4_WIDTH, A4_HEIGHT = 595, 842  # Dimensions in points (1/72 inch)
SLOT_WIDTH, SLOT_HEIGHT = A4_WIDTH / 4, A4_HEIGHT / 4


@dataclass
class Args:
    input_path: Path
    output_path: Path
    convert_to_a4: bool

    @classmethod
    def parse(cls):
        parser = ArgumentParser()

        parser.add_argument('-i', '--input',
                            type=Path,
                            default='input.pdf',
                            help='Path to input PDF file')

        parser.add_argument('-o', '--output',
                            type=Path,
                            default='output.pdf',
                            help='Path to output PDF file')

        parser.add_argument('--a4',
                            action='store_true',
                            help='Only convert each page into A4 aspect ratio')

        args = parser.parse_args()

        return cls(
            input_path=args.input,
            output_path=args.output,
            convert_to_a4=args.a4
        )


@dataclass
class Slot:
    slot_number: int = 0  # 1-indexed
    front_pad: int = 0
    row: int = 0
    col: int = 0
    flipped: bool = False
    blank: bool = False

    @classmethod
    def build_many(cls, *slot_numbers: int, row=0, flipped=False):
        return [
            cls(slot_number=slot_number, row=row, col=col, flipped=flipped)
            for col, slot_number in enumerate(slot_numbers)
        ]

    @classmethod
    def build_blank(cls):
        return cls(blank=True)

    def with_front_padding(self, front_pad):
        kwargs = self.__dict__
        kwargs.update(front_pad=front_pad)
        return self.__class__(**kwargs)

    def page_offset(self):
        return self.slot_number - self.front_pad


class Signature:
    SLOTS: list[Slot] = [
        # Sheet A
        *Slot.build_many(25,  8,  1, 32, row=3, flipped=True),
        *Slot.build_many(24,  9, 16, 17, row=2),
        *Slot.build_many(21, 12, 13, 20, row=1, flipped=True),
        *Slot.build_many(28,  5,  4, 29, row=0),

        # Sheet B
        *Slot.build_many(31,  2,  7, 26, row=3, flipped=True),
        *Slot.build_many(18, 15, 10, 23, row=2),
        *Slot.build_many(19, 14, 11, 22, row=1, flipped=True),
        *Slot.build_many(30,  3,  6, 27, row=0),
    ]

    BLANK_SLOT = Slot.build_blank()

    @classmethod
    def size(cls):
        return len(cls.SLOTS)

    @classmethod
    def assign(cls, idx: int, padding=0) -> Slot:
        front_pad = padding // 2
        back_pad = cls.size() - front_pad
        if front_pad > idx >= back_pad:
            return cls.BLANK_SLOT

        slot = cls.SLOTS[idx]
        return slot.with_front_padding(front_pad=front_pad)

    @classmethod
    def slots(cls, padding=0):
        for i in range(cls.size()):
            sheet_num = i // (cls.size() // 2)
            yield sheet_num, cls.assign(i, padding=padding)


class ConvertToSignatures:
    def call(self, args: Args):
        reader = PdfReader(args.input_path)
        writer = PdfWriter()

        total_pages = len(reader.pages)
        drawn_pages = set()
        num_signatures = ceil(total_pages / Signature.size())
        required_padding = Signature.size() - (total_pages % Signature.size())

        sheets = defaultdict(lambda: PageObject.create_blank_page(width=A4_WIDTH, height=A4_HEIGHT))

        for sig_idx in range(num_signatures):
            # Apply padding blanks only on the final signature
            padding = required_padding if sig_idx == (num_signatures - 1) else 0

            for sheet_num, slot in Signature.slots(padding=padding):
                page_number: int = sig_idx * Signature.size() + slot.page_offset()

                if slot.blank or page_number > total_pages:
                    pass
                elif page_number in drawn_pages:
                    # This happens because Signature has no idea how many pages we have added,
                    # so it can backtrack sometimes when the padding is aggressive (very few
                    # pages in the last signature).
                    pass
                else:
                    page = reader.pages[page_number - 1]
                    self.transform_to_slot(page, slot)

                    sheet = sheets[(sig_idx, sheet_num)]
                    sheet.merge_page(page)

                    drawn_pages.add(page_number)

        for sheet in sheets.values():
            writer.add_page(sheet)

        with open(args.output_path, 'wb') as f:
            writer.write(f)

    def transform_to_slot(self, page: PageObject, slot: Slot):
        mediabox, letterbox = self.letterbox_to_a4_ratio(page)
        page.mediabox = mediabox
        page.add_transformation(letterbox)

        mediabox, to_slot = self.fit_into_slot(page, slot)
        page.mediabox = mediabox
        page.cropbox = mediabox
        page.add_transformation(to_slot)

    def letterbox_to_a4_ratio(self, page):
        w = float(page.mediabox.width)
        h = float(page.mediabox.height)
        transform = Transformation()

        mediabox_scale = dict(sx=A4_WIDTH / w, sy=A4_HEIGHT / h)
        mediabox = page.mediabox.scale(**mediabox_scale)

        content_scale = min(A4_WIDTH / w, A4_HEIGHT / h)
        offset_x = (A4_WIDTH - w * content_scale) / 2
        offset_y = (A4_HEIGHT - h * content_scale) / 2
        transform = transform.scale(sx=content_scale, sy=content_scale)
        transform = transform.translate(tx=offset_x, ty=offset_y)

        return mediabox, transform

    def fit_into_slot(self, page: PageObject, slot: Slot):
        w = float(page.mediabox.width)
        transform = Transformation()

        # Rescale mediabox to A4 size
        mediabox_scale = A4_WIDTH / w
        mediabox = page.mediabox.scale(sx=mediabox_scale, sy=mediabox_scale)

        # Rescale content to slot size
        content_scale = SLOT_WIDTH / w
        transform = transform.scale(sx=content_scale, sy=content_scale)

        # Rotate the page around an axis:
        #   .x
        #   o.  becomes  .o
        #                x.
        # Hence for an in-place rotation, we have to translate towards top-right.
        # It seems like page.rotate could be a simpler option but we're re-scaling anyway
        # so let's avoid that. (Note: 0,0 is bottom-left)
        if slot.flipped:
            transform = transform.rotate(180).translate(tx=SLOT_WIDTH, ty=SLOT_HEIGHT)

        # Finally, move the page to its designated row/column.
        transform = transform.translate(tx=slot.col * SLOT_WIDTH, ty=slot.row * SLOT_HEIGHT)

        return mediabox, transform


class ConvertToA4:
    def call(self, input_path, output_path):
        reader = PdfReader(input_path)
        writer = PdfWriter()

        for page in reader.pages:
            # 1. Create a blank A4 page
            new_page = PageObject.create_blank_page(width=A4_WIDTH, height=A4_HEIGHT)

            # 2. Get source dimensions
            src_w = float(page.mediabox.width)
            src_h = float(page.mediabox.height)

            # 3. Calculate proportional scaling (Fit to A4)
            scale = min(A4_WIDTH / src_w, A4_HEIGHT / src_h)

            # 4. Calculate centering offsets
            new_w = src_w * scale
            new_h = src_h * scale
            offset_x = (A4_WIDTH - new_w) / 2
            offset_y = (A4_HEIGHT - new_h) / 2

            # 5. Apply transformation: Scale then Center
            op = Transformation().translate(tx=offset_x, ty=offset_y)
            page.add_transformation(op)
            page.scale_by(scale)

            new_page.merge_page(page)
            writer.add_page(new_page)

        with open(output_path, 'wb') as f:
            writer.write(f)


if __name__ == '__main__':
    args = Args.parse()

    if args.convert_to_a4:
        ConvertToA4().call(args.input_path, args.output_path)
    else:
        ConvertToSignatures().call(args)
