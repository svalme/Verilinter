// Breadth test suite for ASSIGNEQEXPR
// Category: operators_and_expressions
//
// An assignment operator used as an expression where the language rejects it: without parentheses
// (`if (x = a)`, `a = b = c`), or outside procedural code (a continuous assign, a port connection). The usual cause
// is `=` typed for `==`. An assignment in parentheses in procedural code is legal: PARENTHESIZED_ASSIGNMENT_EXPRESSION.

// breadth: reports | An assignment without parentheses as an if condition is reported: the language rejects it.
// pair: if-condition-bare-vs-parenthesized
module bare_assignment_in_if (
    input  wire a,
    output reg  x,
    output reg  y
);
  always_comb begin
    if (x = a) begin
      y = 1'b1;
    end else begin
      y = 1'b0;
    end
  end
endmodule

// breadth: clean | The same assignment in parentheses is not reported here: the language accepts it, and PARENTHESIZED_ASSIGNMENT_EXPRESSION reports it.
// pair: if-condition-bare-vs-parenthesized
module parenthesized_assignment_in_if (
    input  wire a,
    output reg  x,
    output reg  y
);
  always_comb begin
    if ((x = a)) begin
      y = 1'b1;
    end else begin
      y = 1'b0;
    end
  end
endmodule

// breadth: clean | Equality operator '==' in an if condition is not reported.
module equality_in_if_condition (
    input  wire a,
    input  wire x,
    output reg  y
);
  always_comb begin
    if (x == a) begin
      y = 1'b1;
    end else begin
      y = 1'b0;
    end
  end
endmodule

// breadth: reports | An assignment in parentheses inside a continuous assign is reported: the language rejects an assignment expression outside procedural code.
// pair: ternary-condition-continuous-vs-procedural
module assignment_in_ternary_condition (
    input  wire b,
    output wire d,
    output reg  e
);
  assign d = (e = 1'b1) ? 1'b1 : b;
endmodule

// breadth: clean | The same parenthesized assignment inside procedural code is not reported here.
// pair: ternary-condition-continuous-vs-procedural
module assignment_in_procedural_ternary_condition (
    input  wire b,
    output reg  d,
    output reg  e
);
  always_comb begin
    d = (e = 1'b1) ? 1'b1 : b;
  end
endmodule

// breadth: clean | Equality comparison '==' in a ternary condition is not reported.
module equality_in_ternary_condition (
    input  wire b,
    input  wire e,
    output wire d
);
  assign d = (e == 1'b1) ? 1'b1 : b;
endmodule

// breadth: reports | A chained assignment without parentheses is reported: the language rejects it.
// pair: chained-assignment-bare-vs-parenthesized
module chained_assignment_bare (
    input  wire c,
    output reg  a,
    output reg  b
);
  always_comb begin
    a = b = c;
  end
endmodule

// breadth: clean | The same chained assignment with parentheses is not reported here.
// pair: chained-assignment-bare-vs-parenthesized
module chained_assignment_parenthesized (
    input  wire c,
    output reg  a,
    output reg  b
);
  always_comb begin
    a = (b = c);
  end
endmodule

// breadth: clean | Equality comparison '==' in an assignment right-hand side is not reported.
module equality_rhs_assignment (
    input  wire b,
    input  wire c,
    output reg  a
);
  always_comb begin
    a = (b == c);
  end
endmodule

// breadth: reports | An assignment without parentheses as a while condition is reported: the language rejects it.
// pair: while-condition-bare-vs-parenthesized
module bare_assignment_in_while (
    input  wire clk,
    output reg  [3:0] cnt,
    output reg  [3:0] flag
);
  initial begin
    cnt = 4'd0;
    while (flag = cnt) begin
      cnt = cnt + 4'd1;
    end
  end
endmodule

// breadth: clean | The same assignment in parentheses as a while condition is not reported here.
// pair: while-condition-bare-vs-parenthesized
module parenthesized_assignment_in_while (
    input  wire clk,
    output reg  [3:0] cnt,
    output reg  [3:0] flag
);
  initial begin
    cnt = 4'd0;
    while ((flag = cnt)) begin
      cnt = cnt + 4'd1;
    end
  end
endmodule

// breadth: clean | Equality comparison '==' in a while condition is not reported.
module equality_in_while_condition (
    input  wire clk,
    output reg  [3:0] cnt,
    input  wire [3:0] flag
);
  initial begin
    cnt = 4'd0;
    while (cnt == flag) begin
      cnt = cnt + 4'd1;
    end
  end
endmodule

// breadth: clean | Standalone statement-level blocking assignment is not reported.
module standalone_blocking_assignment (
    input  wire a,
    output reg  y
);
  always_comb begin
    y = a;
  end
endmodule

// breadth: clean | For-loop header initialization and step assignments are not reported.
module for_loop_header_assignments (
    input  wire [3:0] in_data,
    output reg  [3:0] out_data [0:3]
);
  always_comb begin
    for (int i = 0; i < 4; i = i + 1) begin
      out_data[i] = in_data;
    end
  end
endmodule

// breadth: clean | Standalone statement-level nonblocking assignment is not reported.
module nonblocking_assignment_statement (
    input  wire clk,
    input  wire d,
    output reg  q
);
  always_ff @(posedge clk) begin
    q <= d;
  end
endmodule

// breadth: clean | A generate loop step (`i = i + 1`, `j += 2`) is a loop header assignment and is not reported.
module generate_loop_header_assignments (
    input  wire [3:0] in_data,
    output wire [3:0] out_data
);
  genvar n;
  for (n = 0; n < 4; n = n + 1) begin : g_copy
    assign out_data[n] = in_data[n];
  end
  for (genvar j = 0; j < 4; j += 2) begin : g_pair
    wire unused_pair = in_data[j];
  end
endmodule
