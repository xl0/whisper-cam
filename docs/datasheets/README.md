# Data sheets: one extract for each part

What do we rely on in each part, and what is easy to get wrong? Each file gives the source with its checksum, pins, limits, what the design
uses, and what was not checked. The data sheets themselves are not included, because their terms differ; the extracts say where to fetch
them. "In use" means on a board or in the camera as designed now; the others were looked at, or belong to the reference camera.

| Function | In use | Looked at, or used earlier |
|---|---|---|
| Microphones | [SPH0655LM4H-1](SPH0655LM4H-1.md); second type [SPH0641LU4H-1](SPH0641LU4H-1.md) | [SPH0641LM4H-1](SPH0641LM4H-1.md), [SPH6855LM4H-1](SPH6855LM4H-1.md), [IM73D122](IM73D122.md), [T5838](T5838.md) |
| FPGA and its memory | [ECP5 LFE5U-25F](ECP5-hardware.md) | [PG2L50H](PG2L50H.md) (reference), [W25Q256JV](W25Q256JV.md) (reference) |
| Network | [RTL8211F](RTL8211F.md) | [HR911130C](HR911130C.md) (jack, bench board) |
| Buffer that stays open without supply | [74LVC125A](74LVC125A.md) | |
| Level shifter for I2C | [PCA9306](PCA9306.md) | |
| Plug for the camera head's flat cable | [FH34SRJ](FH34SRJ.md) | |
| Temperature | [TMP102](TMP102.md) | |
| Computer | [RK3588](RK3588.md), [RK3588 modules](RK3588-modules.md) | [Dragon Q6A headers](Q6A-headers.md) (development, fallback) |
| Switches and protection of supplies | [TPS259470A](TPS25947.md), [TPS22919](TPS22919.md) | [TPS26600](TPS2660.md), [TPS2121](TPS2121.md), [NCE6050KA](NCE6050KA.md) |
| Converters | [TPS54620](TPS54620.md), [TPS62A02A](TPS62A02.md) | [TPS62933F](TPS62933.md), [RT6365](RT6365.md) (reference) |
| Linear regulators | [TPS7A2018](TPS7A20.md), [TLV757, TLV758](TLV75x.md), [LD39100](LD39100.md) | [TPS7B8133](TPS7B81.md) |
| USB-C power | [HUSB238](HUSB238.md) | [HUSB311](HUSB311.md) (reference) |
| Batteries and charging | | [BQ25756](BQ25756.md), [BQ25798](BQ25798.md), [BQ77915](BQ77915.md), [RRC2057](RRC2057.md), [SC8886](SC8886.md) (reference) |
| Screen | [8DP-CAPLCD](8DP-CAPLCD.md); for the sun [4DHDMI-80](4DHDMI-80.md) | [RVT70HSHNWC00](RVT70HSHNWC00.md) |
| Video camera | [Camera Module 3 Wide](camera-module-3-wide.md) | [B0201](B0201.md) |
| Sound, analog, radio in the reference | | [ES8388](ES8388.md), [OPA2197](OPA2197.md), [LM334](LM334.md), [ADAU7118](ADAU7118.md), [AP6256](AP6256.md) |
| Chips not identified | | [unknown markings](unknown-markings.md) |

Parts on the boards that have **no extract yet**: LMK1C1104 (clock buffer), W25Q128JV (flash; its larger sister W25Q256JV has one),
TPS7A9001 and TLV75518 (regulators of the small board), TPS2116 (supply switch), USB3320C and CH347F (USB), CH334R (hub), PCF8563 (clock),
STM32G031 and STM32F072 (controllers), HT7533-1. The board documents quote their data sheets directly.
