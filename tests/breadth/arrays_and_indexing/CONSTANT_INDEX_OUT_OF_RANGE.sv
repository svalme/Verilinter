// breadth: reports | A bit-select past the end of a vector.
module top(input logic [7:0] r, output logic o);
  assign o = r[8];
endmodule

// breadth: reports | The outer index of a two-dimensional packed vector past its outer dimension.
module top(output logic o);
  logic [2:0][7:0] a;
  assign o = a[3][0];
endmodule

// breadth: reports | The inner index past the inner dimension.
// pair: inner-index
module top(output logic o);
  logic [2:0][7:0] a;
  assign o = a[1][8];
endmodule

// breadth: clean | The same selector shape with an inner index inside its own dimension.
// pair: inner-index
module top(output logic o);
  logic [2:0][7:0] a;
  assign o = a[1][7];
endmodule

// breadth: clean | Each selector of a two-dimensional packed vector is checked against its own dimension, not the outer one.
module top(output logic [15:0] o1);
  logic [2:0][15:0] a;
  assign o1 = a[2][15:0];
endmodule

// breadth: reports | An indexed part-select wider than the inner dimension.
module top(output logic o);
  logic [2:0][7:0] a;
  assign o = a[0][0 +: 9];
endmodule

// breadth: clean | A part-select of the declared range.
module top(input logic [7:0] r, output logic [3:0] o);
  assign o = r[7:4];
endmodule

// breadth: gap | An index past the end of an unpacked array dimension is not checked yet.
module top(output logic [3:0] o);
  logic [3:0] arr [4];
  assign o = arr[4];
endmodule

// breadth: reports | A select past the end of a vector whose width names a parameter, in an instance that gives the narrower width.
// pair: width-from-parameter
module leaf #(parameter int N = 8)(input logic [N-1:0] v, output logic o);
  assign o = v[6];
endmodule
module top(input logic [3:0] a, output logic o);
  leaf #(.N(4)) u (.v(a), .o(o));
endmodule

// breadth: clean | The same select in an instance that gives a width the index fits in.
// pair: width-from-parameter
module leaf #(parameter int N = 8)(input logic [N-1:0] v, output logic o);
  assign o = v[6];
endmodule
module top(input logic [7:0] a, output logic o);
  leaf #(.N(8)) u (.v(a), .o(o));
endmodule

// breadth: clean | The default width is too narrow for the index, and every instance overrides it with a width that fits.
// pair: default-against-instance
module leaf #(parameter int N = 4)(input logic [N-1:0] v, output logic o);
  assign o = v[6];
endmodule
module top(input logic [7:0] a, output logic o);
  leaf #(.N(8)) u (.v(a), .o(o));
endmodule

// breadth: reports | The default width is too narrow and an instance uses it.
// pair: default-against-instance
module leaf #(parameter int N = 4)(input logic [N-1:0] v, output logic o);
  assign o = v[6];
endmodule
module top(input logic [3:0] a, output logic o);
  leaf u (.v(a), .o(o));
endmodule

// breadth: reports | The type of the vector is a typedef whose width names a parameter: the select is judged against the instance.
module leaf #(parameter int N = 8)(input logic [N-1:0] v, output logic o);
  typedef logic [N-1:0] word_t;
  word_t w;
  assign w = v;
  assign o = w[6];
endmodule
module top(input logic [3:0] a, output logic o);
  leaf #(.N(4)) u (.v(a), .o(o));
endmodule

// breadth: reports | The bit of an element of an unpacked array whose element width names a parameter.
module leaf #(parameter int N = 8)(input logic [N-1:0] v [2], output logic o);
  assign o = v[1][6];
endmodule
module top(input logic [3:0] a [2], output logic o);
  leaf #(.N(4)) u (.v(a), .o(o));
endmodule

// breadth: gap | An element index past the size of an unpacked array that names a parameter is not checked.
module leaf #(parameter int N = 8)(input logic [7:0] m [N], output logic [7:0] y);
  assign y = m[6];
endmodule
module top(input logic [7:0] a [4], output logic [7:0] y);
  leaf #(.N(4)) u (.m(a), .y(y));
endmodule

// breadth: clean | The select sits in the arm of a conditional expression that the instance never takes (the condition is a parameter that is off).
// pair: guarded-arm
module leaf #(parameter bit LAST = 1, parameter int W = 34)(input logic [W-1:0] m, output logic a);
  localparam int OFF = W;
  assign a = LAST ? m[OFF] : 1'b1;
endmodule
module top(input logic [33:0] m, output logic a);
  leaf #(.LAST(0), .W(34)) u (.m(m), .a(a));
endmodule

// breadth: reports | The same select in an instance that takes the arm.
// pair: guarded-arm
module leaf #(parameter bit LAST = 1, parameter int W = 34)(input logic [W-1:0] m, output logic a);
  localparam int OFF = W;
  assign a = LAST ? m[OFF] : 1'b1;
endmodule
module top(input logic [33:0] m, output logic a);
  leaf #(.LAST(1), .W(34)) u (.m(m), .a(a));
endmodule

// breadth: reports | The same select under a condition that is not a constant, as the compiler also reports it.
module leaf #(parameter int W = 34)(input logic [W-1:0] m, input logic c, output logic a);
  localparam int OFF = W;
  assign a = c ? m[OFF] : 1'b1;
endmodule
module top(input logic [33:0] m, input logic c, output logic a);
  leaf #(.W(34)) u (.m(m), .c(c), .a(a));
endmodule

// breadth: clean | The select is in the branch of an if statement whose condition is off in the instance.
module leaf #(parameter bit LAST = 1, parameter int W = 34)(input logic [W-1:0] m, output logic a);
  localparam int OFF = W;
  always_comb begin
    if (LAST) a = m[OFF];
    else a = 1'b0;
  end
endmodule
module top(input logic [33:0] m, output logic a);
  leaf #(.LAST(0), .W(34)) u (.m(m), .a(a));
endmodule

// breadth: reports | The width of the vector is `$bits` of another signal: the select is judged against the width the compiler gives it.
// pair: width-from-bits
module top(input logic [7:0] r, output logic o);
  logic [$bits(r)-1:0] v;
  assign v = r;
  assign o = v[9];
endmodule

// breadth: clean | The same declaration with an index inside the width.
// pair: width-from-bits
module top(input logic [7:0] r, output logic o);
  logic [$bits(r)-1:0] v;
  assign v = r;
  assign o = v[7];
endmodule

// breadth: reports | The width of the vector is the result of a function call: the select is judged against the width the compiler gives it.
// pair: width-from-function
module top(input logic [3:0] r, output logic o);
  function automatic int width_of();
    return 4;
  endfunction
  logic [width_of()-1:0] v;
  assign v = r;
  assign o = v[9];
endmodule

// breadth: clean | The same declaration with an index inside the width.
// pair: width-from-function
module top(input logic [3:0] r, output logic o);
  function automatic int width_of();
    return 4;
  endfunction
  logic [width_of()-1:0] v;
  assign v = r;
  assign o = v[3];
endmodule

// breadth: clean | A select of a localparam is not judged: an override of a parameter can give it a value of any width.
module top(output logic o);
  localparam logic [3:0] P = 4'b1010;
  assign o = P[7];
endmodule
