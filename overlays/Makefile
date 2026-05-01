DTC       ?= dtc
OVERLAYS  = mcp2518fd-can0.dtbo mcp2518fd-can1.dtbo
INSTALL   = /boot/firmware/overlays

all: $(OVERLAYS)

%.dtbo: %-overlay.dts
	$(DTC) -@ -I dts -O dtb -o $@ $<

install: all
	sudo cp $(OVERLAYS) $(INSTALL)/
	@echo "Overlays installed to $(INSTALL)/"
	@echo "Add the following to /boot/firmware/config.txt if not already present:"
	@echo "  dtoverlay=mcp2518fd-can0,oscillator=40000000,interrupt=25"
	@echo "  dtoverlay=mcp2518fd-can1,oscillator=40000000,interrupt=24"

clean:
	rm -f $(OVERLAYS)

.PHONY: all install clean
