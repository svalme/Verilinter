// breadth: reports | A product of two 4-bit signals has 8 bits of capacity, so a 4-bit input formal loses the upper half.
// pair: product-capacity
module top(input logic [3:0] p, q, output logic [3:0] o);
  function automatic logic [3:0] f(input logic [3:0] x);
    return x;
  endfunction
  assign o = f(p * q);
endmodule

// breadth: clean | An input formal as wide as the sum of the factor widths holds the full product.
// pair: product-capacity
module top(input logic [3:0] p, q, output logic [7:0] o);
  function automatic logic [7:0] f(input logic [7:0] x);
    return x;
  endfunction
  assign o = f(p * q);
endmodule

// breadth: reports | A task input is judged the same way as a function input.
// pair: task-capacity
module top(input logic [3:0] p, q, output logic [3:0] o);
  task automatic t(input logic [3:0] x, output logic [3:0] y);
    y = x;
  endtask
  always_comb t(p * q, o);
endmodule

// breadth: clean | A task input wide enough for the product.
// pair: task-capacity
module top(input logic [3:0] p, q, output logic [7:0] o);
  task automatic t(input logic [7:0] x, output logic [7:0] y);
    y = x;
  endtask
  always_comb t(p * q, o);
endmodule

// breadth: reports | A named argument is read the same way as an ordered one.
// pair: named-capacity
module top(input logic [3:0] p, q, output logic [3:0] o);
  function automatic logic [3:0] f(input logic [3:0] x);
    return x;
  endfunction
  assign o = f(.x(p * q));
endmodule

// breadth: clean | A named argument to a formal wide enough for the product.
// pair: named-capacity
module top(input logic [3:0] p, q, output logic [7:0] o);
  function automatic logic [7:0] f(input logic [7:0] x);
    return x;
  endfunction
  assign o = f(.x(p * q));
endmodule

// breadth: reports | A sum with an operand wider than the formal exceeds the formal width in the capacity policy.
// pair: sum-capacity
module top(input logic [7:0] p, input logic [3:0] q, output logic [3:0] o);
  function automatic logic [3:0] f(input logic [3:0] x);
    return x;
  endfunction
  assign o = f(p + q);
endmodule

// breadth: clean | A sum of operands no wider than the formal is not judged by capacity (the carry is not modeled).
// pair: sum-capacity
module top(input logic [3:0] p, q, output logic [3:0] o);
  function automatic logic [3:0] f(input logic [3:0] x);
    return x;
  endfunction
  assign o = f(p + q);
endmodule

// breadth: reports | A signedness cast around the product leaves its bits as they are.
// pair: signed-cast-capacity
module top(input logic [3:0] p, q, output logic [3:0] o);
  function automatic logic signed [3:0] f(input logic signed [3:0] x);
    return x;
  endfunction
  assign o = f($signed(p * q));
endmodule

// breadth: clean | A size cast states the width the author wants, so the product inside it is a boundary.
// pair: signed-cast-capacity
module top(input logic [3:0] p, q, output logic [3:0] o);
  function automatic logic [3:0] f(input logic [3:0] x);
    return x;
  endfunction
  assign o = f(4'(p * q));
endmodule

// breadth: clean | An output argument is the target of the formal's value, so no expression is sized by the formal.
module top(input logic [3:0] p, output logic [3:0] o);
  task automatic t(input logic [3:0] x, output logic [3:0] y);
    y = x;
  endtask
  always_comb t(p, o);
endmodule

// breadth: clean | A plain signal argument has no arithmetic whose bits could be lost.
module top(input logic [3:0] p, output logic [3:0] o);
  function automatic logic [3:0] f(input logic [3:0] x);
    return x;
  endfunction
  assign o = f(p);
endmodule

// breadth: clean | The capacity of a width that follows a parameter is judged in each instance: this instance's formal holds the product.
module top #(parameter int W = 8) (input logic [3:0] p, q, output logic [W-1:0] o);
  function automatic logic [W-1:0] f(input logic [W-1:0] x);
    return x;
  endfunction
  assign o = f(p * q);
endmodule

// breadth: reports | The capacity of a width that follows a parameter is judged in each instance: this instance's formal loses bits.
module top #(parameter int W = 4) (input logic [3:0] p, q, output logic [W-1:0] o);
  function automatic logic [W-1:0] f(input logic [W-1:0] x);
    return x;
  endfunction
  assign o = f(p * q);
endmodule
