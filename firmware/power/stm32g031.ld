/* SPDX-License-Identifier: MIT */
/* STM32G031G8: 64 KB flash, the last 2 KB page for the settings; 8 KB SRAM. */
MEMORY
{
  FLASH (rx) : ORIGIN = 0x08000000, LENGTH = 62K
  RAM (rwx)  : ORIGIN = 0x20000000, LENGTH = 8K
}
ENTRY(Reset_Handler)
STACK = 1K;

SECTIONS
{
  .text : { KEEP(*(.vectors)) *(.text*) *(.rodata*) . = ALIGN(4); } > FLASH
  .ARM.exidx : { *(.ARM.exidx*) } > FLASH
  .data : { . = ALIGN(4); _sdata = .; *(.data*) . = ALIGN(4); _edata = .; } > RAM AT > FLASH
  _sidata = LOADADDR(.data);
  .bss (NOLOAD) : { . = ALIGN(4); _sbss = .; *(.bss*) *(COMMON) . = ALIGN(4); _ebss = .; } > RAM
  .noinit (NOLOAD) : { *(.noinit*) } > RAM
  _estack = ORIGIN(RAM) + LENGTH(RAM);
  ASSERT(. + STACK <= _estack, "no room for the stack")
}
