import random
from reportlab.pdfgen import canvas

def generate_debug_pdf(output_path, num_pages=50):
    c = canvas.Canvas(output_path)

    for i in range(1, num_pages + 1):
        # 1. Random dimensions for aspect ratio testing
        width = random.randint(200, 800)
        height = random.randint(200, 800)
        c.setPageSize((width, height))

        # 2. Random background color
        r, g, b = random.random(), random.random(), random.random()
        c.setFillColorRGB(r, g, b)

        # 3. Draw a rectangle filling the entire MediaBox
        c.rect(0, 0, width, height, fill=1, stroke=0)

        # 4. High-contrast text label
        # Simple luminance check to pick black or white text
        lum = (0.299 * r + 0.587 * g + 0.114 * b)
        if lum > 0.5:
            c.setFillColorRGB(0, 0, 0)
        else:
            c.setFillColorRGB(1, 1, 1)
        
        c.setFont("Helvetica-Bold", 40)
        c.drawCentredString(width / 2, height / 2, f"Page {i}")
        
        # 5. Visual "Edge" markers
        c.setFont("Helvetica", 12)
        c.drawString(10, height - 20, "TOP-LEFT")
        c.drawString(width - 80, 10, "BOT-RIGHT")

        c.showPage()

    c.save()

if __name__ == "__main__":
    generate_debug_pdf("debug_test.pdf")
    print("Success! 'debug_test.pdf' generated.")