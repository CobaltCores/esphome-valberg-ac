#pragma once

#include <cmath>
#include <cstdint>

#include "esphome/components/climate/climate.h"
#include "esphome/components/remote_transmitter/remote_transmitter.h"
#include "esphome/core/component.h"
#include "esphome/core/log.h"

namespace esphome {
namespace valberg_ac {

// Protocol summary:
// - IRIN is the demodulated remote-control input on the AC board, not a 38 kHz
//   LED path. Commands are sent as 56 bits / 7 bytes, MSB first:
//   [0x18, MM, FS, TT, 0x00, 0x00, CC].
// - MM carries power/mode plus a "last button" command flag. Known mode bits:
//   Cool=1, Dry=2, Fan=4, bit7=power, bit4=fan command, bit5=temp command.
// - FS carries fan speed (1/2/4) and swing bit 0x20 when supported. Dry forces
//   FS=1. TT is 0x10 + (target_celsius - 16) in Cool, otherwise 0x10.
// - IR checksum is CC = two's-complement of MM+FS+TT.
// - SDA feedback is decoded in valberg-ac.yaml as 9 captured bytes:
//   bytes 1/2 are repeated in 3/4 for stable display/state frames, byte 5 is a
//   state family, byte 6 carries status/demand, byte 7 marks transitions
//   (0x88), and byte 8 is checked as sum(natural bytes 0..7)+0x5A.
class ValbergClimate : public climate::Climate, public Component {
 public:
  void set_transmitter(remote_transmitter::RemoteTransmitterComponent *transmitter) { this->transmitter_ = transmitter; }

  void setup() override {
    this->mode = climate::CLIMATE_MODE_OFF;
    this->target_temperature = NAN;
    this->fan_mode = climate::CLIMATE_FAN_LOW;
    this->swing_mode = climate::CLIMATE_SWING_OFF;

    this->update_action_();
  }

  void dump_config() override { LOG_CLIMATE("", "Valberg AC", this); }

  climate::ClimateTraits traits() override {
    auto traits = climate::ClimateTraits();
    traits.add_supported_mode(climate::CLIMATE_MODE_OFF);
    traits.add_supported_mode(climate::CLIMATE_MODE_COOL);
    traits.add_supported_mode(climate::CLIMATE_MODE_DRY);
    traits.add_supported_mode(climate::CLIMATE_MODE_FAN_ONLY);
    traits.add_supported_fan_mode(climate::CLIMATE_FAN_LOW);
    traits.add_supported_fan_mode(climate::CLIMATE_FAN_MEDIUM);
    traits.add_supported_fan_mode(climate::CLIMATE_FAN_HIGH);
    traits.add_supported_swing_mode(climate::CLIMATE_SWING_OFF);
    traits.add_supported_swing_mode(climate::CLIMATE_SWING_VERTICAL);
    traits.add_feature_flags(climate::CLIMATE_SUPPORTS_CURRENT_TEMPERATURE);
    traits.add_feature_flags(climate::CLIMATE_SUPPORTS_ACTION);
    traits.set_visual_min_temperature(16.0f);
    traits.set_visual_max_temperature(31.0f);
    traits.set_visual_temperature_step(1.0f);
    return traits;
  }

  void control(const climate::ClimateCall &call) override {
    bool send = false;
    bool mode_changed = false;
    bool target_changed = false;
    bool fan_changed = false;
    bool swing_changed = false;

    if (call.get_mode().has_value()) {
      const auto requested_mode = *call.get_mode();
      if (requested_mode != this->mode) {
        this->mode = requested_mode;
        this->apply_mode_to_desired_(this->mode);
        send = true;
        mode_changed = true;
      }
    }

    if (call.get_target_temperature().has_value()) {
      const float requested = *call.get_target_temperature();
      int target = static_cast<int>(requested + 0.5f);
      if (target < 16)
        target = 16;
      if (target > 31)
        target = 31;
      if (target != this->desired_target_temperature_ || std::isnan(this->target_temperature)) {
        this->desired_target_temperature_ = target;
        this->target_temperature = static_cast<float>(target);
        send = true;
        target_changed = true;
      }
    }

    if (call.get_fan_mode().has_value()) {
      const auto requested_fan = *call.get_fan_mode();
      const int requested_fan_code = this->fan_mode_to_code_(requested_fan);
      if (!this->fan_mode.has_value() || requested_fan != *this->fan_mode || requested_fan_code != this->desired_fan_code_) {
        this->fan_mode = requested_fan;
        this->desired_fan_code_ = requested_fan_code;
        send = true;
        fan_changed = true;
      }
    }

    if (call.get_swing_mode().has_value()) {
      const auto requested_swing = *call.get_swing_mode();
      const bool requested_swing_on = requested_swing != climate::CLIMATE_SWING_OFF;
      if (requested_swing != this->swing_mode || requested_swing_on != this->desired_swing_on_) {
        this->swing_mode = requested_swing;
        this->desired_swing_on_ = requested_swing_on;
        send = true;
        swing_changed = true;
      }
    }

    this->update_action_();
    this->publish_state();

    if (send) {
      const uint8_t command_flag = this->select_command_flag_(mode_changed, target_changed, fan_changed, swing_changed);
      if (command_flag != COMMAND_FLAG_NONE)
        this->request_send_(command_flag);
    }
  }

  void set_mode_from_bus(int mode_code) {
    if (this->should_hold_command_state_from_bus_())
      return;

    if (mode_code == 0) {
      this->desired_power_on_ = false;
      this->mode = climate::CLIMATE_MODE_OFF;
    } else {
      this->desired_power_on_ = true;
      if (mode_code == 1) {
        this->desired_mode_code_ = 1;
        this->mode = climate::CLIMATE_MODE_COOL;
      } else if (mode_code == 2) {
        this->desired_mode_code_ = 2;
        this->mode = climate::CLIMATE_MODE_DRY;
      } else if (mode_code == 4) {
        this->desired_mode_code_ = 4;
        this->mode = climate::CLIMATE_MODE_FAN_ONLY;
      }
    }
    this->update_action_();
  }

  void set_target_from_bus(float target_temperature) {
    if (std::isnan(target_temperature))
      return;
    int target = static_cast<int>(target_temperature + 0.5f);
    if (target < 16)
      target = 16;
    if (target > 31)
      target = 31;
    if (this->should_hold_command_state_from_bus_())
      return;

    this->desired_target_temperature_ = target;
    this->target_temperature = static_cast<float>(target);
  }

  void clear_target_from_bus() {
    if (this->should_hold_command_state_from_bus_())
      return;
    this->target_temperature = NAN;
  }

  void set_current_temperature_from_bus(float current_temperature) { this->current_temperature = current_temperature; }

  void clear_current_temperature_from_bus() { this->current_temperature = NAN; }

  void set_fan_from_bus(int speed) {
    if (speed < 1 || speed > 3)
      return;
    if (this->should_hold_command_state_from_bus_())
      return;

    this->desired_fan_code_ = speed == 1 ? 1 : (speed == 2 ? 2 : 4);
    if (speed == 1)
      this->fan_mode = climate::CLIMATE_FAN_LOW;
    else if (speed == 2)
      this->fan_mode = climate::CLIMATE_FAN_MEDIUM;
    else
      this->fan_mode = climate::CLIMATE_FAN_HIGH;
  }

  void set_cooling_demand_from_bus(bool demand) {
    this->cooling_demand_known_ = true;
    this->cooling_demand_ = demand;
    this->update_action_();
  }

  bool mode_differs_from_bus(int mode_code) const {
    if (this->should_hold_command_state_from_bus_())
      return false;

    climate::ClimateMode expected = climate::CLIMATE_MODE_OFF;
    if (mode_code == 1)
      expected = climate::CLIMATE_MODE_COOL;
    else if (mode_code == 2)
      expected = climate::CLIMATE_MODE_DRY;
    else if (mode_code == 4)
      expected = climate::CLIMATE_MODE_FAN_ONLY;
    return this->mode != expected;
  }

  bool target_differs_from_bus(float target_temperature) const {
    if (this->should_hold_command_state_from_bus_())
      return false;

    return std::isnan(this->target_temperature) || std::fabs(this->target_temperature - target_temperature) >= 0.5f;
  }

  bool target_clear_differs_from_bus() const {
    if (this->should_hold_command_state_from_bus_())
      return false;
    return !std::isnan(this->target_temperature);
  }

  bool current_temperature_differs_from_bus(float current_temperature) const {
    return std::isnan(this->current_temperature) || std::fabs(this->current_temperature - current_temperature) >= 0.5f;
  }

  bool current_temperature_clear_differs_from_bus() const { return !std::isnan(this->current_temperature); }

  bool fan_differs_from_bus(int speed) const {
    if (this->should_hold_command_state_from_bus_())
      return false;

    if (speed < 1 || speed > 3)
      return false;
    if (!this->fan_mode.has_value())
      return true;
    return this->fan_mode_to_code_(*this->fan_mode) != (speed == 1 ? 1 : (speed == 2 ? 2 : 4));
  }

  bool cooling_demand_differs_from_bus(bool demand) const {
    return !this->cooling_demand_known_ || this->cooling_demand_ != demand;
  }

  void publish_bus_state() {
    this->update_action_();
    this->sync_desired_from_climate_();
    this->publish_state();
  }

 protected:
  static int fan_mode_to_code_(climate::ClimateFanMode fan_mode) {
    if (fan_mode == climate::CLIMATE_FAN_MEDIUM)
      return 2;
    if (fan_mode == climate::CLIMATE_FAN_HIGH)
      return 4;
    return 1;
  }

  void apply_mode_to_desired_(climate::ClimateMode mode) {
    if (mode == climate::CLIMATE_MODE_OFF) {
      this->desired_power_on_ = false;
    } else if (mode == climate::CLIMATE_MODE_COOL) {
      this->desired_power_on_ = true;
      this->desired_mode_code_ = 1;
    } else if (mode == climate::CLIMATE_MODE_DRY) {
      this->desired_power_on_ = true;
      this->desired_mode_code_ = 2;
    } else if (mode == climate::CLIMATE_MODE_FAN_ONLY) {
      this->desired_power_on_ = true;
      this->desired_mode_code_ = 4;
    }
  }

  void sync_desired_from_climate_() {
    this->apply_mode_to_desired_(this->mode);
    if (!std::isnan(this->target_temperature)) {
      int target = static_cast<int>(this->target_temperature + 0.5f);
      if (target >= 16 && target <= 31)
        this->desired_target_temperature_ = target;
    }
    if (this->fan_mode.has_value())
      this->desired_fan_code_ = this->fan_mode_to_code_(*this->fan_mode);
    this->desired_swing_on_ = this->swing_mode != climate::CLIMATE_SWING_OFF;
  }

  void update_action_() {
    if (this->mode == climate::CLIMATE_MODE_OFF) {
      this->action = climate::CLIMATE_ACTION_OFF;
    } else if (this->mode == climate::CLIMATE_MODE_FAN_ONLY) {
      this->action = climate::CLIMATE_ACTION_FAN;
    } else if (this->mode == climate::CLIMATE_MODE_DRY) {
      this->action = this->cooling_demand_ ? climate::CLIMATE_ACTION_DRYING : climate::CLIMATE_ACTION_IDLE;
    } else if (this->mode == climate::CLIMATE_MODE_COOL) {
      this->action = this->cooling_demand_ ? climate::CLIMATE_ACTION_COOLING : climate::CLIMATE_ACTION_IDLE;
    } else {
      this->action = climate::CLIMATE_ACTION_IDLE;
    }
  }

  bool should_send_command_(uint8_t command_flag) const {
    if (command_flag == COMMAND_FLAG_NONE)
      return false;

    const bool is_cool = this->desired_mode_code_ == 1;
    const bool is_fan = this->desired_mode_code_ == 4;

    if (command_flag == 0x10 && (!this->desired_power_on_ || (!is_cool && !is_fan)))
      return false;
    if (command_flag == 0x20 && (!this->desired_power_on_ || !is_cool))
      return false;
    if (command_flag == 0x40 && (!this->desired_power_on_ || (!is_cool && !is_fan)))
      return false;
    return true;
  }

  uint8_t select_command_flag_(bool mode_changed, bool target_changed, bool fan_changed, bool swing_changed) const {
    if (mode_changed)
      return 0;
    if (fan_changed)
      return 0x10;
    if (swing_changed)
      return 0x40;
    if (target_changed && this->desired_mode_code_ == 1 && this->desired_power_on_)
      return 0x20;
    // Seule la consigne a change hors Cool allume: stocker sans emettre,
    // sinon on renverrait une trame mode/power redondante (bip inutile).
    return COMMAND_FLAG_NONE;
  }

  void request_send_(uint8_t command_flag) {
    if (!this->should_send_command_(command_flag))
      return;

    const uint32_t now = millis();
    if (!this->have_last_tx_ || now - this->last_tx_ms_ >= MIN_TX_GAP_MS) {
      this->cancel_timeout("deferred_tx");
      this->pending_tx_ = false;
      this->send_current_state_(command_flag);
      return;
    }

    this->pending_command_flag_ = command_flag;
    this->pending_tx_ = true;
    const uint32_t wait_ms = MIN_TX_GAP_MS - (now - this->last_tx_ms_);
    ESP_LOGI("valberg_ac", "TX queued in %lu ms", (unsigned long) wait_ms);
    this->cancel_timeout("deferred_tx");
    this->set_timeout("deferred_tx", wait_ms, [this]() {
      if (!this->pending_tx_)
        return;
      const uint8_t command_flag = this->pending_command_flag_;
      this->pending_tx_ = false;
      this->send_current_state_(command_flag);
    });
  }

  bool should_hold_command_state_from_bus_() const {
    if (this->pending_tx_)
      return true;
    return this->have_last_tx_ && millis() - this->last_tx_ms_ < BUS_COMMAND_HOLD_MS;
  }

  void send_current_state_(uint8_t command_flag) {
    if (this->transmitter_ == nullptr) {
      ESP_LOGW("valberg_ac", "No IRIN transmitter configured");
      return;
    }

    if (!this->should_send_command_(command_flag))
      return;

    const bool is_cool = this->desired_mode_code_ == 1;
    const bool is_dry = this->desired_mode_code_ == 2;
    const bool is_fan = this->desired_mode_code_ == 4;

    uint8_t mm = this->desired_mode_code_;
    if (this->desired_power_on_) {
      mm |= 0x80;
      if (command_flag == 0x10 && (is_cool || is_fan))
        mm |= 0x10;
      if (command_flag == 0x20 && is_cool)
        mm |= 0x20;
    }

    uint8_t fs = is_dry ? 0x01 : static_cast<uint8_t>(this->desired_fan_code_);
    if (!is_dry && this->desired_swing_on_)
      fs |= 0x20;

    uint8_t tt = is_cool ? static_cast<uint8_t>(0x10 + (this->desired_target_temperature_ - 16)) : 0x10;
    const uint8_t cc = static_cast<uint8_t>((0x100 - ((mm + fs + tt) & 0xFF)) & 0xFF);
    const uint8_t frame[7] = {
        0x18,
        mm,
        fs,
        tt,
        0x00,
        0x00,
        cc,
    };

    const uint32_t now = millis();
    bool same_as_last_frame = this->have_last_frame_;
    for (uint8_t i = 0; i < 7; i++)
      same_as_last_frame = same_as_last_frame && (this->last_frame_[i] == frame[i]);
    // Ne pas rafraichir last_frame_ms_ ici: la fenetre court depuis la
    // derniere emission reelle, sinon des tentatives repetees < 12 s
    // bloqueraient la trame indefiniment.
    if (same_as_last_frame && now - this->last_frame_ms_ < DUPLICATE_TX_GAP_MS) {
      ESP_LOGW("valberg_ac", "Duplicate TX suppressed natural=18 %02X %02X %02X 00 00 %02X", mm, fs, tt, cc);
      return;
    }

    ESP_LOGI("valberg_ac", "TX natural=18 %02X %02X %02X 00 00 %02X", mm, fs, tt, cc);

    auto call = this->transmitter_->transmit();
    auto *data = call.get_data();
    data->set_carrier_frequency(0);
    data->reserve(116);
    data->mark(8800);
    data->space(4400);
    for (uint8_t byte : frame) {
      for (int bit = 7; bit >= 0; bit--) {
        data->mark(500);
        data->space((byte & (1U << bit)) ? 1690 : 600);
      }
    }
    data->mark(500);
    data->space(25000);
    call.perform();

    this->last_tx_ms_ = millis();
    this->have_last_tx_ = true;
    this->last_frame_ms_ = this->last_tx_ms_;
    for (uint8_t i = 0; i < 7; i++)
      this->last_frame_[i] = frame[i];
    this->have_last_frame_ = true;
  }

  static constexpr uint32_t MIN_TX_GAP_MS = 1000;
  static constexpr uint32_t DUPLICATE_TX_GAP_MS = 12000;
  static constexpr uint32_t BUS_COMMAND_HOLD_MS = 1500;
  static constexpr uint8_t COMMAND_FLAG_NONE = 0xFF;
  remote_transmitter::RemoteTransmitterComponent *transmitter_{nullptr};
  bool desired_power_on_{false};
  uint8_t desired_mode_code_{4};
  uint8_t desired_fan_code_{1};
  int desired_target_temperature_{24};
  bool desired_swing_on_{false};
  bool cooling_demand_known_{false};
  bool cooling_demand_{false};
  bool have_last_tx_{false};
  uint32_t last_tx_ms_{0};
  bool pending_tx_{false};
  uint8_t pending_command_flag_{0};
  bool have_last_frame_{false};
  uint32_t last_frame_ms_{0};
  uint8_t last_frame_[7]{};
};

}  // namespace valberg_ac
}  // namespace esphome
