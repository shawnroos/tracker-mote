/* CE copies code to a runtime address, then zeros the adjacent BSS. */
SECTIONS {
  . = ORIGIN_ADDR;
  .code : {
    *(.text*) *(.rodata*) *(.data*)
    . = ALIGN(8);
  }
  .bss (NOLOAD) : {
    *(.bss*) *(COMMON)
    . = ALIGN(8);
  }
  /DISCARD/ : { *(.ARM.exidx*) *(.ARM.extab*) *(.comment*) *(.ARM.attributes*) }
}
