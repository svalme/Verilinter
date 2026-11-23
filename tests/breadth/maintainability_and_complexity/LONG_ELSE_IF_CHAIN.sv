// Breadth test suite for LONG_ELSE_IF_CHAIN
// Category: maintainability_and_complexity
//
// A convention rule: an if / else-if chain past 10 branches is reported once, on the first branch past the limit.
// The chain is one decision, so DEEPLY_NESTED_BLOCK does not count it.

// breadth: reports | A chain of eleven branches is reported on the eleventh.
// pair: chain-length-at-the-limit
module chain_of_eleven (
    input  wire [7:0] sel,
    output reg  [7:0] y
);
  always_comb begin
    if (sel == 8'd0) y = 8'd0;
    else if (sel == 8'd1) y = 8'd1;
    else if (sel == 8'd2) y = 8'd2;
    else if (sel == 8'd3) y = 8'd3;
    else if (sel == 8'd4) y = 8'd4;
    else if (sel == 8'd5) y = 8'd5;
    else if (sel == 8'd6) y = 8'd6;
    else if (sel == 8'd7) y = 8'd7;
    else if (sel == 8'd8) y = 8'd8;
    else if (sel == 8'd9) y = 8'd9;
    else if (sel == 8'd10) y = 8'd10;
    else y = 8'd255;
  end
endmodule

// breadth: clean | A chain of ten branches is within the limit.
// pair: chain-length-at-the-limit
module chain_of_ten (
    input  wire [7:0] sel,
    output reg  [7:0] y
);
  always_comb begin
    if (sel == 8'd0) y = 8'd0;
    else if (sel == 8'd1) y = 8'd1;
    else if (sel == 8'd2) y = 8'd2;
    else if (sel == 8'd3) y = 8'd3;
    else if (sel == 8'd4) y = 8'd4;
    else if (sel == 8'd5) y = 8'd5;
    else if (sel == 8'd6) y = 8'd6;
    else if (sel == 8'd7) y = 8'd7;
    else if (sel == 8'd8) y = 8'd8;
    else if (sel == 8'd9) y = 8'd9;
    else y = 8'd255;
  end
endmodule

// breadth: reports | A chain of twenty branches is reported once, not on every branch past the limit.
module chain_of_twenty (
    input  wire [7:0] sel,
    output reg  [7:0] y
);
  always_comb begin
    if (sel == 8'd0) y = 8'd0;
    else if (sel == 8'd1) y = 8'd1;
    else if (sel == 8'd2) y = 8'd2;
    else if (sel == 8'd3) y = 8'd3;
    else if (sel == 8'd4) y = 8'd4;
    else if (sel == 8'd5) y = 8'd5;
    else if (sel == 8'd6) y = 8'd6;
    else if (sel == 8'd7) y = 8'd7;
    else if (sel == 8'd8) y = 8'd8;
    else if (sel == 8'd9) y = 8'd9;
    else if (sel == 8'd10) y = 8'd10;
    else if (sel == 8'd11) y = 8'd11;
    else if (sel == 8'd12) y = 8'd12;
    else if (sel == 8'd13) y = 8'd13;
    else if (sel == 8'd14) y = 8'd14;
    else if (sel == 8'd15) y = 8'd15;
    else if (sel == 8'd16) y = 8'd16;
    else if (sel == 8'd17) y = 8'd17;
    else if (sel == 8'd18) y = 8'd18;
    else if (sel == 8'd19) y = 8'd19;
    else y = 8'd255;
  end
endmodule

// breadth: reports | A chain written with unique0 on its first if is the same chain and is reported.
// pair: priority-qualifier
module unique0_chain_of_eleven (
    input  wire [7:0] sel,
    output reg  [7:0] y
);
  always_comb begin
    unique0 if (sel == 8'd0) y = 8'd0;
    else if (sel == 8'd1) y = 8'd1;
    else if (sel == 8'd2) y = 8'd2;
    else if (sel == 8'd3) y = 8'd3;
    else if (sel == 8'd4) y = 8'd4;
    else if (sel == 8'd5) y = 8'd5;
    else if (sel == 8'd6) y = 8'd6;
    else if (sel == 8'd7) y = 8'd7;
    else if (sel == 8'd8) y = 8'd8;
    else if (sel == 8'd9) y = 8'd9;
    else if (sel == 8'd10) y = 8'd10;
    else y = 8'd255;
  end
endmodule

// breadth: clean | A chain of ten branches with unique0 is within the limit.
// pair: priority-qualifier
module unique0_chain_of_ten (
    input  wire [7:0] sel,
    output reg  [7:0] y
);
  always_comb begin
    unique0 if (sel == 8'd0) y = 8'd0;
    else if (sel == 8'd1) y = 8'd1;
    else if (sel == 8'd2) y = 8'd2;
    else if (sel == 8'd3) y = 8'd3;
    else if (sel == 8'd4) y = 8'd4;
    else if (sel == 8'd5) y = 8'd5;
    else if (sel == 8'd6) y = 8'd6;
    else if (sel == 8'd7) y = 8'd7;
    else if (sel == 8'd8) y = 8'd8;
    else if (sel == 8'd9) y = 8'd9;
    else y = 8'd255;
  end
endmodule

// breadth: clean | Long else begin if ... end nesting is not a chain; DEEPLY_NESTED_BLOCK reports nesting, not this rule.
// pair: nested-else-is-not-a-chain
module nested_else_not_a_chain (
    input  wire [7:0] sel,
    output reg  [7:0] y
);
  always_comb begin
    y = 8'd255;
    if (sel == 8'd0) y = 8'd0;
    else begin
      if (sel == 8'd1) y = 8'd1;
      else begin
        if (sel == 8'd2) y = 8'd2;
        else begin
          if (sel == 8'd3) y = 8'd3;
        end
      end
    end
  end
endmodule

// breadth: reports | A chain of eleven branches that sits inside another statement is still a chain.
// pair: nested-else-is-not-a-chain
module chain_inside_a_branch (
    input  wire       en,
    input  wire [7:0] sel,
    output reg  [7:0] y
);
  always_comb begin
    y = 8'd255;
    if (en) begin
      if (sel == 8'd0) y = 8'd0;
      else if (sel == 8'd1) y = 8'd1;
      else if (sel == 8'd2) y = 8'd2;
      else if (sel == 8'd3) y = 8'd3;
      else if (sel == 8'd4) y = 8'd4;
      else if (sel == 8'd5) y = 8'd5;
      else if (sel == 8'd6) y = 8'd6;
      else if (sel == 8'd7) y = 8'd7;
      else if (sel == 8'd8) y = 8'd8;
      else if (sel == 8'd9) y = 8'd9;
      else if (sel == 8'd10) y = 8'd10;
    end
  end
endmodule
