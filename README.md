# Oasis Sand Table for Home Assistant

Controls an Oasis sand table that runs the community firmware from
[WillyGarage/oasis-sand-table](https://github.com/WillyGarage/oasis-sand-table),
over your own network. Tested with an Oasis Mini on firmware v8.17.

It does **not** work with Grounded's own software. For that, use
[ha-oasis-control](https://github.com/natekspencer/ha-oasis-control). This project
is not affiliated with Grounded Labs or WillyGarage.

## Install

1. In HACS or Marketplace, add this repository as a custom repository
   (type: Integration), and download it.
2. Restart Home Assistant.
3. Go to **Settings > Devices & services**. The table is usually discovered; if not,
   choose **Add integration > Oasis Sand Table** and enter its address.

If the table's address changes, discovery updates it. You can also change it with
**Reconfigure**.

## What you get

| Entity | What it does |
|---|---|
| Drawing | The drawings stored on the table. Choosing one does not start it. |
| Draw selected, Draw random design, Smooth sand | Start the motors. Available once the home position is known. |
| Pause, Resume, Stop | Stop is available whenever the table can be reached, and also ends continuous drawing. |
| Find home position | Needed after a fault, or if power was lost during a drawing. |
| Continuous drawing | Draws one design after another. |
| Time between drawings, Draw at power-up, Erase before drawing | Settings kept on the table. |
| Light | On/off, color, brightness and the table's effects. |
| Effect color 1 to 6 | The colors for the "My colors" effects. Turn one on to use it, and pick its color. |
| Activity, Current drawing, Progress, Time remaining | Updated every 5 seconds. |
| Problem, Home position known | Diagnostics; Problem has the reason as an attribute. |

If the table is busy, **Draw selected** adds the drawing to the table's queue.
With **Erase before drawing** on, the table smooths the sand first, which the
firmware's author puts at about 17 minutes.

### Rainbow and multi-color effects

**Rainbow**, **My colors: blend**, **My colors: bands** and **My colors: fade**, and the
**Effect color** entities, need firmware with a color palette (`led_pal` in `/status`,
`mode=rainbow|flow|bands|fade` and `pal1` to `pal6` on `/led`). Plain v8.17 does not have
one, and there they are not shown. After updating the firmware, reload the integration.

## Example

```yaml
actions:
  - action: select.select_option
    target:
      entity_id: select.oasis_sand_table_drawing
    data:
      option: Galaxy
  - action: button.press
    target:
      entity_id: button.oasis_sand_table_draw_selected
```

## Security

The firmware has no password for these commands: anyone on the same network can
control the table. Do not expose it to the internet.
