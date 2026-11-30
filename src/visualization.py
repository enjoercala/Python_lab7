from PIL import Image, ImageDraw

def save_preview(page, data, path, dpi=150):
    pix=page.get_pixmap(dpi=dpi,alpha=False)
    im=Image.frombytes('RGB',(pix.width,pix.height),pix.samples)
    draw=ImageDraw.Draw(im)
    for b in data.blocks:
        draw.rectangle(b.bbox_px,outline='red',width=2)
    im.save(path)
