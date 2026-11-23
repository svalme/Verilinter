// Breadth test suite for MISSING_STATE_REGISTER_RESET
// Category: fsms
//
// Tests detection of state registers in async-reset procedural blocks where the
// state register is not assigned inside the reset branch, contrasting with
// fully reset state registers, synchronous reset blocks, and non-state registers.

// breadth: reports | State register in async-reset block omitted from reset branch is reported.
// pair: p1
module async_reset_missing_state_assignment (
    input  wire clk,
    input  wire rst_n,
    output reg  z
);
  localparam [1:0] IDLE = 2'b00;
  localparam [1:0] RUN  = 2'b01;
  reg [1:0] state;

  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      z <= 1'b0; // Resets output z, but omits state
    end else begin
      case (state)
        IDLE:    state <= RUN;
        RUN:     state <= IDLE;
        default: state <= IDLE;
      endcase
    end
  end
endmodule

// breadth: clean | State register in async-reset block initialized inside reset branch is not reported.
// pair: p1
module async_reset_covering_state (
    input  wire clk,
    input  wire rst_n,
    output reg  z
);
  localparam [1:0] IDLE = 2'b00;
  localparam [1:0] RUN  = 2'b01;
  reg [1:0] state;

  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      state <= IDLE;
      z     <= 1'b0;
    end else begin
      case (state)
        IDLE:    state <= RUN;
        RUN:     state <= IDLE;
        default: state <= IDLE;
      endcase
    end
  end
endmodule

// breadth: reports | Active-high async-reset block omitting current_state register assignment is reported.
// pair: p2
module active_high_async_reset_missing_state (
    input  wire clk,
    input  wire rst_high,
    output reg  flag
);
  localparam [1:0] S0 = 2'b00;
  localparam [1:0] S1 = 2'b01;
  reg [1:0] current_state;

  always_ff @(posedge clk or posedge rst_high) begin
    if (rst_high) begin
      flag <= 1'b0;
    end else begin
      case (current_state)
        S0:      current_state <= S1;
        S1:      current_state <= S0;
        default: current_state <= S0;
      endcase
    end
  end
endmodule

// breadth: clean | Active-high async-reset block initializing current_state register is not reported.
// pair: p2
module active_high_async_reset_covering_state (
    input  wire clk,
    input  wire rst_high,
    output reg  flag
);
  localparam [1:0] S0 = 2'b00;
  localparam [1:0] S1 = 2'b01;
  reg [1:0] current_state;

  always_ff @(posedge clk or posedge rst_high) begin
    if (rst_high) begin
      current_state <= S0;
      flag          <= 1'b0;
    end else begin
      case (current_state)
        S0:      current_state <= S1;
        S1:      current_state <= S0;
        default: current_state <= S0;
      endcase
    end
  end
endmodule

// breadth: reports | Two-process FSM state register omitted from async-reset branch is reported.
// pair: p3
module two_process_async_missing_state (
    input  wire clk,
    input  wire rst_n,
    output reg  out_sig
);
  reg [1:0] state, next_state;

  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      out_sig <= 1'b0; // State is missing from reset branch
    end else begin
      state <= next_state;
    end
  end

  always_comb begin
    case (state)
      2'b00:   next_state = 2'b01;
      2'b01:   next_state = 2'b00;
      default: next_state = 2'b00;
    endcase
  end
endmodule

// breadth: clean | Two-process FSM state register properly assigned in async-reset branch is not reported.
// pair: p3
module two_process_async_covering_state (
    input  wire clk,
    input  wire rst_n,
    output reg  out_sig
);
  reg [1:0] state, next_state;

  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      state   <= 2'b00;
      out_sig <= 1'b0;
    end else begin
      state <= next_state;
    end
  end

  always_comb begin
    case (state)
      2'b00:   next_state = 2'b01;
      2'b01:   next_state = 2'b00;
      default: next_state = 2'b00;
    endcase
  end
endmodule

// breadth: reports | Empty async-reset branch leaving state register uninitialized is reported.
// pair: p4
module empty_reset_branch_missing_state (
    input  wire clk,
    input  wire rst_n
);
  reg [1:0] state;

  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      // Empty reset branch: state unassigned
    end else begin
      case (state)
        2'b00:   state <= 2'b01;
        2'b01:   state <= 2'b00;
        default: state <= 2'b00;
      endcase
    end
  end
endmodule

// breadth: clean | Synchronous reset sequential block is not reported by MISSING_STATE_REGISTER_RESET.
// pair: p4
module sync_reset_block_clean_for_this_rule (
    input  wire clk,
    input  wire rst
);
  // Synchronous reset has no structural sensitivity marker: rule is async-only
  reg [1:0] state;

  always_ff @(posedge clk) begin
    if (rst) state <= 2'b00;
    else case (state)
      2'b00:   state <= 2'b01;
      2'b01:   state <= 2'b00;
      default: state <= 2'b00;
    endcase
  end
endmodule

// breadth: clean | Non-state datapath register without case statement is not reported.
module non_state_register_missing_reset (
    input  wire       clk,
    input  wire       rst_n,
    input  wire [7:0] d,
    output reg  [7:0] q
);
  // Pure datapath register without case statement is not an FSM state register
  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      // q not assigned
    end else begin
      q <= d;
    end
  end
endmodule

// breadth: clean | Enum-typed state register properly assigned in async-reset branch is not reported.
module enum_state_async_reset_covered (
    input  wire clk,
    input  wire rst_n
);
  typedef enum logic [1:0] {
    ST_0 = 2'b00,
    ST_1 = 2'b01
  } fsm_t;

  fsm_t st;

  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) st <= ST_0;
    else case (st)
      ST_0:    st <= ST_1;
      ST_1:    st <= ST_0;
      default: st <= ST_0;
    endcase
  end
endmodule

// breadth: clean | A qualified asynchronous reset tested in the reset branch covers the state register.
// pair: qualified-reset-covers-state-vs-other-signal
package rst_pkg;
  logic rst_n;
endpackage
module top(input clk, input d, output logic o);
  typedef enum logic [1:0] {IDLE, RUN, DONE} st_t;
  st_t state;
  always_ff @(posedge clk or negedge rst_pkg::rst_n) begin
    if (!rst_pkg::rst_n) state <= IDLE;
    else case (state)
      IDLE: state <= d ? RUN : IDLE;
      RUN: state <= DONE;
      default: state <= IDLE;
    endcase
  end
  assign o = state == DONE;
endmodule

// breadth: reports | A qualified asynchronous reset tested in the reset branch that leaves the state register unassigned is reported.
// pair: qualified-reset-covers-state-vs-other-signal
package rst_pkg_missing;
  logic rst_n;
endpackage
module top_qualified_state_missing(input clk, input d, output logic o, output logic z);
  typedef enum logic [1:0] {IDLE, RUN, DONE} st_t;
  st_t state;
  always_ff @(posedge clk or negedge rst_pkg_missing::rst_n) begin
    if (!rst_pkg_missing::rst_n) z <= 1'b0;
    else case (state)
      IDLE: state <= d ? RUN : IDLE;
      RUN: state <= DONE;
      default: state <= IDLE;
    endcase
  end
  assign o = state == DONE;
endmodule

// breadth: gap | A qualified reset listed in the sensitivity list and tested only by a plain signal of the same name is never tested, so the block has no reset branch and a missing state reset is not reported (the clock rule reports the block).
package rst_pkg;
  logic rst_n;
endpackage
module top(input clk, input rst_n, input d, output logic o);
  typedef enum logic [1:0] {IDLE, RUN, DONE} st_t;
  st_t state;
  always_ff @(posedge clk or negedge rst_pkg::rst_n) begin
    if (!rst_n) state <= IDLE;
    else case (state)
      IDLE: state <= d ? RUN : IDLE;
      RUN: state <= DONE;
      default: state <= IDLE;
    endcase
  end
  assign o = state == DONE;
endmodule

// breadth: reports | An asynchronous reset asserted in the else branch of its test leaves the state register unassigned there, so the register is reported.
// pair: inverted-polarity-reset-branch
module inverted_reset_state_missing(input clk, input rst_n, input en, input d, output logic o, output logic z);
  typedef enum logic [1:0] {IDLE, RUN, DONE} st_t;
  st_t state;
  always_ff @(posedge clk or negedge rst_n) begin
    if (rst_n) begin
    case (state)
      IDLE: state <= d ? RUN : IDLE;
      RUN: state <= DONE;
      default: state <= IDLE;
    endcase
    end else z <= 1'b0;
  end
  assign o = state == DONE;
endmodule

// breadth: clean | An asynchronous reset asserted in the else branch of its test that assigns the state register there is not reported.
// pair: inverted-polarity-reset-branch
module inverted_reset_state_assigned(input clk, input rst_n, input en, input d, output logic o, output logic z);
  typedef enum logic [1:0] {IDLE, RUN, DONE} st_t;
  st_t state;
  always_ff @(posedge clk or negedge rst_n) begin
    if (rst_n) begin
    case (state)
      IDLE: state <= d ? RUN : IDLE;
      RUN: state <= DONE;
      default: state <= IDLE;
    endcase
    end else begin
      state <= IDLE;
      z <= 1'b0;
    end
  end
  assign o = state == DONE;
endmodule

// breadth: reports | A reset tested after another statement of the block, with the state register missing from its reset branch, is reported.
// pair: reset-tested-after-another-statement
module late_reset_state_missing(input clk, input rst_n, input en, input d, output logic o, output logic z);
  typedef enum logic [1:0] {IDLE, RUN, DONE} st_t;
  st_t state;
  always_ff @(posedge clk or negedge rst_n) begin
    z <= d;
    if (!rst_n) z <= 1'b0;
    else begin
    case (state)
      IDLE: state <= d ? RUN : IDLE;
      RUN: state <= DONE;
      default: state <= IDLE;
    endcase
    end
  end
  assign o = state == DONE;
endmodule

// breadth: clean | A reset tested after another statement of the block that assigns the state register in its reset branch is not reported.
// pair: reset-tested-after-another-statement
module late_reset_state_assigned(input clk, input rst_n, input en, input d, output logic o, output logic z);
  typedef enum logic [1:0] {IDLE, RUN, DONE} st_t;
  st_t state;
  always_ff @(posedge clk or negedge rst_n) begin
    z <= d;
    if (!rst_n) state <= IDLE;
    else begin
    case (state)
      IDLE: state <= d ? RUN : IDLE;
      RUN: state <= DONE;
      default: state <= IDLE;
    endcase
    end
  end
  assign o = state == DONE;
endmodule

// breadth: gap | A condition true in both reset and normal operation does not say which branch asserts the reset, so a missing state reset is not reported.
module reset_branch_unknown_state_missing(input clk, input rst_n, input en, input d, output logic o, output logic z);
  typedef enum logic [1:0] {IDLE, RUN, DONE} st_t;
  st_t state;
  always_ff @(posedge clk or negedge rst_n) begin
    if (rst_n || en) begin
    case (state)
      IDLE: state <= d ? RUN : IDLE;
      RUN: state <= DONE;
      default: state <= IDLE;
    endcase
    end else z <= 1'b0;
  end
  assign o = state == DONE;
endmodule

// breadth: gap | A reset listed in the sensitivity list that no condition tests leaves the state register unreset, and this rule does not report it: the block has no reset branch, and the code does not say whether the second edge signal is a reset or a second clock.
module listed_reset_never_tested(input clk, input rst_n, input en, input d, output logic o, output logic z);
  typedef enum logic [1:0] {IDLE, RUN, DONE} st_t;
  st_t state;
  always_ff @(posedge clk or negedge rst_n) begin
    case (state)
      IDLE: state <= d ? RUN : IDLE;
      RUN: state <= DONE;
      default: state <= IDLE;
    endcase
  end
  assign o = state == DONE;
endmodule
