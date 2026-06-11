import esphome.codegen as cg
import esphome.config_validation as cv
from esphome.components import climate, remote_transmitter
from esphome.const import CONF_ID

from . import valberg_ac_ns

DEPENDENCIES = ["remote_transmitter"]
AUTO_LOAD = ["climate"]

CONF_TRANSMITTER_ID = "transmitter_id"

ValbergClimate = valberg_ac_ns.class_(
    "ValbergClimate", climate.Climate, cg.Component
)

CONFIG_SCHEMA = climate.climate_schema(ValbergClimate).extend(
    {
        cv.GenerateID(): cv.declare_id(ValbergClimate),
        cv.Required(CONF_TRANSMITTER_ID): cv.use_id(
            remote_transmitter.RemoteTransmitterComponent
        ),
    }
)


async def to_code(config):
    var = cg.new_Pvariable(config[CONF_ID])
    await cg.register_component(var, config)
    await climate.register_climate(var, config)

    transmitter = await cg.get_variable(config[CONF_TRANSMITTER_ID])
    cg.add(var.set_transmitter(transmitter))
