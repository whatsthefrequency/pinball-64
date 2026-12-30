# make         build the cartridge into dist/       make run    play it in VICE
# make frames  render the table again               make tiles  encode the pictures again       make test
# make ntsc    the same for an NTSC machine            make run-ntsc    play it in VICE
B := build
all: dist/jotun-pinball-bx3d.crt
dist/jotun-pinball-bx3d.crt: $(B)/pinball.crt
	mkdir -p dist && cp $< $@
frames:
	tools/render.sh && tools/render.sh depth
tiles:
	python3 tools/encode.py
$(B)/data.inc: tools/mkcrt.py tools/config.py tools/physics.py tools/table.py tools/music.py tools/logo.py $(B)/enc/table.npz
	python3 tools/mkcrt.py tables
$(B)/boot.bin: src/boot.s src/boot.cfg
	ca65 -o $(B)/boot.o src/boot.s && ld65 -C src/boot.cfg -o $@ $(B)/boot.o
$(B)/main.bin: $(wildcard src/*.s) src/main.cfg tools/cart.sh $(B)/data.inc
	tools/cart.sh $(B)
$(B)/pinball.crt: $(B)/main.bin $(B)/boot.bin tools/mkcrt.py tools/music.py $(B)/enc/table.npz
	python3 tools/mkcrt.py link
run: all
	XDG_DATA_DIRS="/opt/homebrew/share:$$XDG_DATA_DIRS" x64sc -pal +easyflashcrtwrite -VICIIborders 0 -VICIIpalette colodore -joyopposite -addconfig tools/keys.vicerc -cartcrt $(B)/pinball.crt
ntsc: dist/jotun-pinball-bx3d-ntsc.crt
dist/jotun-pinball-bx3d-ntsc.crt: $(B)/pinball.crt
	export NTSC=1; tools/cart.sh $(B)/ntsc -D NTSC=1 && python3 tools/mkcrt.py link && mkdir -p dist && cp $(B)/ntsc/pinball.crt $@
run-ntsc: ntsc
	XDG_DATA_DIRS="/opt/homebrew/share:$$XDG_DATA_DIRS" x64sc -ntsc +easyflashcrtwrite -VICIIborders 0 -VICIIpalette colodore -joyopposite -addconfig tools/keys.vicerc -cartcrt dist/jotun-pinball-bx3d-ntsc.crt
test: all
	tools/test.sh
.PHONY: all frames tiles run test ntsc run-ntsc
