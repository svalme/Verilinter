// Breadth test suite for PARENTHESIZED_ASSIGNMENT_EXPRESSION
// Category: operators_and_expressions
//
// An assignment written in parentheses inside an expression in procedural code. The language accepts it, and it reads
// like a comparison typed with one `=`. Without the parentheses, or outside procedural code, the language rejects the
// assignment: ASSIGNEQEXPR.

// breadth: reports | A parenthesized assignment as an if condition is reported: the language accepts it, and nothing shows it was meant.
// pair: if-condition-parenthesized-vs-bare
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

// breadth: clean | The same assignment without parentheses is not reported here: the language rejects it, and ASSIGNEQEXPR reports it.
// pair: if-condition-parenthesized-vs-bare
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

// breadth: reports | A parenthesized assignment in a ternary condition inside procedural code is reported.
// pair: ternary-condition-procedural-vs-continuous
module assignment_in_procedural_ternary_condition (
    input  wire b,
    output reg  d,
    output reg  e
);
  always_comb begin
    d = (e = 1'b1) ? 1'b1 : b;
  end
endmodule

// breadth: clean | The same parenthesized assignment inside a continuous assign is not reported here: the language rejects it, and ASSIGNEQEXPR reports it.
// pair: ternary-condition-procedural-vs-continuous
module assignment_in_ternary_condition (
    input  wire b,
    output wire d,
    output reg  e
);
  assign d = (e = 1'b1) ? 1'b1 : b;
endmodule

// breadth: reports | A parenthesized assignment on the right-hand side of an assignment is reported.
// pair: chained-assignment-parenthesized-vs-bare
module chained_assignment_parenthesized (
    input  wire c,
    output reg  a,
    output reg  b
);
  always_comb begin
    a = (b = c);
  end
endmodule

// breadth: clean | The same chained assignment without parentheses is not reported here.
// pair: chained-assignment-parenthesized-vs-bare
module chained_assignment_bare (
    input  wire c,
    output reg  a,
    output reg  b
);
  always_comb begin
    a = b = c;
  end
endmodule

// breadth: reports | A parenthesized assignment as a while condition is reported.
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

// breadth: reports | A parenthesized assignment in an initial block condition is reported.
module parenthesized_assignment_in_initial (
    output reg  flag,
    output reg  y
);
  initial begin
    if ((flag = 1'b1)) y = 1'b0;
  end
endmodule

// breadth: reports | A parenthesized assignment inside a function body is reported.
module parenthesized_assignment_in_function (
    input  wire a,
    output wire y
);
  function automatic logic pick(input logic v);
    logic t;
    return (t = v);
  endfunction
  assign y = pick(a);
endmodule

// breadth: clean | Equality comparison '==' in an if condition is not reported.
module equality_in_if_condition (
    input  wire a,
    input  wire x,
    output reg  y
);
  always_comb begin
    if ((x == a)) begin
      y = 1'b1;
    end else begin
      y = 1'b0;
    end
  end
endmodule

// breadth: clean | A statement-level assignment is not reported.
module standalone_assignment (
    input  wire a,
    output reg  y
);
  always_comb begin
    y = a;
  end
endmodule

// breadth: clean | For-loop header assignments are not reported.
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
