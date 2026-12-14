// breadth: reports | A product of two 4-bit signals has 8 bits of capacity, so a 4-bit input port loses the upper half.
// pair: product-capacity
module child(input [3:0] a);
endmodule
module top;
  wire [3:0] p, q;
  child u1(.a(p * q));
endmodule

// breadth: clean | An input port as wide as the sum of the factor widths holds the full product.
// pair: product-capacity
module child(input [7:0] a);
endmodule
module top;
  wire [3:0] p, q;
  child u1(.a(p * q));
endmodule

// breadth: reports | A positional connection is read the same way as a named one.
// pair: positional-capacity
module child(input [3:0] a);
endmodule
module top;
  wire [3:0] p, q;
  child u1(p * q);
endmodule

// breadth: clean | A positional connection to a port wide enough for the product.
// pair: positional-capacity
module child(input [7:0] a);
endmodule
module top;
  wire [3:0] p, q;
  child u1(p * q);
endmodule

// breadth: reports | A sum with an operand wider than the port exceeds the port width in the capacity policy.
// pair: sum-capacity
module child(input [3:0] a);
endmodule
module top;
  wire [7:0] p;
  wire [3:0] q;
  child u1(.a(p + q));
endmodule

// breadth: clean | A sum of operands no wider than the port is not judged by capacity (the carry is not modeled).
// pair: sum-capacity
module child(input [3:0] a);
endmodule
module top;
  wire [3:0] p, q;
  child u1(.a(p + q));
endmodule

// breadth: reports | A signedness cast around the product leaves its bits as they are.
// pair: signed-cast-capacity
module child(input signed [3:0] a);
endmodule
module top;
  wire [3:0] p, q;
  child u1(.a($signed(p * q)));
endmodule

// breadth: clean | A size cast states the width the author wants, so the product inside it is a boundary.
// pair: signed-cast-capacity
module child(input [3:0] a);
endmodule
module top;
  wire [3:0] p, q;
  child u1(.a(4'(p * q)));
endmodule

// breadth: clean | An output connection is the target of the port's value, so no expression is sized by the port.
module child(output [3:0] a);
  assign a = 4'd1;
endmodule
module top;
  wire [7:0] w;
  child u1(.a(w));
endmodule

// breadth: clean | The capacity of a width that follows a parameter is judged in each instance: this instance's port holds the product.
module child #(parameter int W = 8) (input [W-1:0] a);
endmodule
module top;
  wire [3:0] p, q;
  child #(.W(8)) u1(.a(p * q));
endmodule

// breadth: reports | The capacity of a width that follows a parameter is judged in each instance: this instance's port loses bits.
module child #(parameter int W = 8) (input [W-1:0] a);
endmodule
module top;
  wire [3:0] p, q;
  child #(.W(4)) u1(.a(p * q));
endmodule

// breadth: clean | A shorthand connection has no expression written, so the equivalence rule owns it.
module child(input [3:0] a);
endmodule
module top;
  wire [3:0] a;
  child u1(.a);
endmodule
