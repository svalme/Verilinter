// Breadth test suite for DEEPLY_NESTED_BLOCK
// Category: maintainability_and_complexity
//
// Tests detection of procedural blocks exceeding maximum nesting depth (_MAX_NESTING_DEPTH = 4),
// covering mixed if/case/block hierarchies, contrasting with blocks within depth limits,
// loop statements (which do not count toward depth), and flat else-if chains.

// breadth: reports | Nested if-statements exceeding maximum procedural depth of 4 are reported.
// pair: p1
module nested_if_exceeds_depth (
    input  wire a,
    input  wire b,
    output reg  y
);
  always_comb begin // 1
    if (a) begin // 2, 3
      if (b) begin // 4, 5: Exceeds 4 levels of nesting
        y = 1'b1;
      end
    end
  end
endmodule

// breadth: clean | Single nested if-statement within depth 3 is not reported.
// pair: p1
module nested_if_within_depth (
    input  wire a,
    output reg  y
);
  always_comb begin // 1
    if (a) begin // 2, 3: Depth 3 is within the limit of 4
      y = 1'b1;
    end
  end
endmodule

// breadth: reports | If-statement nested inside a case branch exceeding maximum depth is reported.
// pair: p2
module mixed_case_and_if_deep (
    input  wire [1:0] sel,
    input  wire       cond,
    output reg        y
);
  always_comb begin // 1
    case (sel) // 2
      2'd0: begin // 3
        if (cond) begin // 4, 5: Exceeds limit
          y = 1'b1;
        end
      end
      default: begin
        y = 1'b0;
      end
    endcase
  end
endmodule

// breadth: clean | Case statement with wrapped branch within depth 3 is not reported.
// pair: p2
module case_within_depth (
    input  wire [1:0] sel,
    output reg        y
);
  always_comb begin // 1
    case (sel) // 2
      2'd0: begin // 3: Within limit
        y = 1'b1;
      end
      default: begin
        y = 1'b0;
      end
    endcase
  end
endmodule

// breadth: reports | Sequential always_ff block with nested conditionals exceeding maximum depth is reported.
// pair: p3
module sequential_nested_ifs_deep (
    input  wire clk,
    input  wire en1,
    input  wire en2,
    output reg  q
);
  always_ff @(posedge clk) begin // 1
    if (en1) begin // 2, 3
      if (en2) begin // 4, 5: Exceeds limit
        q <= 1'b1;
      end
    end
  end
endmodule

// breadth: clean | Sequential always_ff block with single conditional within depth 3 is not reported.
// pair: p3
module sequential_if_within_depth (
    input  wire clk,
    input  wire en,
    output reg  q
);
  always_ff @(posedge clk) begin // 1
    if (en) begin // 2, 3: Within limit
      q <= 1'b1;
    end
  end
endmodule

// breadth: clean | Nested for-loops without conditional blocks do not increment nesting depth counter and are not reported.
// pair: p4
module nested_loops_do_not_add_depth (
    output reg [3:0] matrix [0:1][0:1]
);
  // Loop statements (for/while/repeat) are not counted toward procedural nesting depth
  always_comb begin
    for (int i = 0; i < 2; i = i + 1) begin
      for (int j = 0; j < 2; j = j + 1) begin
        matrix[i][j] = 4'd0;
      end
    end
  end
endmodule

// breadth: reports | Bare begin-end blocks deeply nested to level 5 are reported.
// pair: p4
module bare_blocks_exceed_depth (
    output reg y
);
  always_comb begin // 1
    begin // 2
      begin // 3
        begin // 4
          begin // 5: Exceeds limit
            y = 1'b1;
          end
        end
      end
    end
  end
endmodule

// breadth: clean | Flat else-if chain without nested block statements is not reported.
module long_elseif_chain_clean (
    input  wire [3:0] code_in,
    output reg  [3:0] code_out
);
  // An else-if chain without nested block statements stays flat
  always_comb begin
    if (code_in == 4'd0)
      code_out = 4'd0;
    else if (code_in == 4'd1)
      code_out = 4'd1;
    else if (code_in == 4'd2)
      code_out = 4'd2;
    else
      code_out = 4'd3;
  end
endmodule

// breadth: clean | Function body with simple conditional within depth limits is not reported.
module function_body_within_depth (
    input  wire [3:0] a,
    output wire [3:0] y
);
  function automatic [3:0] clamp(input [3:0] val);
    if (val > 4'd10) begin
      clamp = 4'd10;
    end else begin
      clamp = val;
    end
  endfunction

  assign y = clamp(a);
endmodule

// breadth: clean | An else-if chain whose branches are begin/end blocks is one decision, so its branches are not extra nesting levels.
// pair: else-if-chain-versus-nested-else
module else_if_chain_with_blocks (
    input  wire [7:0] sel,
    output reg  [7:0] y
);
  always_comb begin
    if (sel == 8'd0) begin y = 8'd0; end
    else if (sel == 8'd1) begin y = 8'd1; end
    else if (sel == 8'd2) begin y = 8'd2; end
    else if (sel == 8'd3) begin y = 8'd3; end
    else if (sel == 8'd4) begin y = 8'd4; end
    else if (sel == 8'd5) begin y = 8'd5; end
    else begin y = 8'd255; end
  end
endmodule

// breadth: reports | The same decisions written as else begin if ... end are nested, so they count as nesting levels.
// expect: 2
// pair: else-if-chain-versus-nested-else
module nested_else_blocks (
    input  wire [7:0] sel,
    output reg  [7:0] y
);
  always_comb begin
    if (sel == 8'd0) begin y = 8'd0; end
    else begin
      if (sel == 8'd1) begin y = 8'd1; end
      else begin
        if (sel == 8'd2) begin y = 8'd2; end
        else begin
          if (sel == 8'd3) begin y = 8'd3; end
          else begin y = 8'd255; end
        end
      end
    end
  end
endmodule

// breadth: reports | An else-if chain whose branch holds nested statements counts the nesting inside the branch, not the chain.
// pair: chain-branch-nesting
module chain_branch_with_deep_nesting (
    input  wire [7:0] sel,
    input  wire       a,
    input  wire       b,
    input  wire       c,
    output reg  [7:0] y
);
  always_comb begin
    y = 8'd0;
    if (sel == 8'd0) begin
      y = 8'd1;
    end else if (sel == 8'd1) begin
      if (a) begin
        if (b) begin
          if (c) begin
            y = 8'd2;
          end
        end
      end
    end
  end
endmodule

// breadth: clean | An else-if chain whose branches hold shallow statements is not reported however many branches it has.
// pair: chain-branch-nesting
module long_chain_shallow_branches (
    input  wire [7:0] sel,
    output reg  [7:0] y
);
  always_comb begin
    if (sel == 8'd0) begin y = 8'd0; end
    else if (sel == 8'd1) begin y = 8'd1; end
    else if (sel == 8'd2) begin y = 8'd2; end
    else if (sel == 8'd3) begin y = 8'd3; end
    else if (sel == 8'd4) begin y = 8'd4; end
    else if (sel == 8'd5) begin y = 8'd5; end
    else if (sel == 8'd6) begin y = 8'd6; end
    else if (sel == 8'd7) begin y = 8'd7; end
    else if (sel == 8'd8) begin y = 8'd8; end
    else if (sel == 8'd9) begin y = 8'd9; end
    else if (sel == 8'd10) begin y = 8'd10; end
    else if (sel == 8'd11) begin y = 8'd11; end
    else if (sel == 8'd12) begin y = 8'd12; end
    else if (sel == 8'd13) begin y = 8'd13; end
    else begin y = 8'd255; end
  end
endmodule

// breadth: reports | The branch blocks of one chain sit at the same level, so a chain whose blocks are at the threshold is reported once, on the first branch block.
module chain_branches_at_threshold (
    input  wire       clk,
    input  wire       rst_n,
    input  wire       clear,
    input  wire       load,
    input  wire       hold,
    input  wire [7:0] d,
    output reg  [7:0] q
);
  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      q <= 8'd0;
    end else begin
      if (clear) begin
        q <= 8'd0;
      end else if (load) begin
        q <= d;
      end else if (hold) begin
        q <= q;
      end else begin
        q <= 8'd1;
      end
    end
  end
endmodule

// breadth: reports | The two branches of a plain if else are not a chain, so each branch block at the threshold is reported.
// expect: 2
module plain_if_else_at_threshold (
    input  wire       clk,
    input  wire       rst_n,
    input  wire       clear,
    input  wire [7:0] d,
    output reg  [7:0] q
);
  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      q <= 8'd0;
    end else begin
      if (clear) begin
        q <= 8'd0;
      end else begin
        q <= d;
      end
    end
  end
endmodule

// breadth: reports | A chain whose first branch is a single statement is reported on its first branch that is a block, once.
module chain_first_branch_not_a_block (
    input  wire       clk,
    input  wire       rst_n,
    input  wire       clear,
    input  wire       load,
    input  wire       hold,
    input  wire [7:0] d,
    output reg  [7:0] q
);
  always_ff @(posedge clk or negedge rst_n) begin
    if (!rst_n) begin
      q <= 8'd0;
    end else begin
      if (clear) q <= 8'd0;
      else if (load) begin
        q <= d;
      end else if (hold) begin
        q <= q;
      end
    end
  end
endmodule
