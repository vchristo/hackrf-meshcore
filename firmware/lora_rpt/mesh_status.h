#pragma once
#include <stdint.h>

struct __attribute__((packed)) MeshStatus {
  uint16_t batt_milli_volts;
  uint16_t curr_tx_queue_len;
  int16_t noise_floor;
  int16_t last_rssi;
  uint32_t n_packets_recv;
  uint32_t n_packets_sent;
  uint32_t total_air_time_secs;
  uint32_t total_up_time_secs;
  uint32_t n_sent_flood;
  uint32_t n_sent_direct;
  uint32_t n_recv_flood;
  uint32_t n_recv_direct;
  uint16_t err_events;
  int16_t last_snr;
  uint16_t n_direct_dups;
  uint16_t n_flood_dups;
  uint32_t total_rx_air_time_secs;
  uint32_t n_recv_errors;
};

static_assert(sizeof(MeshStatus) == 56,
              "Invalid MeshStatus size");
