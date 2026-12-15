// Breadth test suite for ARRAY_INDEX_WIDTH_TOO_NARROW
// Category: arrays_and_indexing
//
// Tests an unpacked array whose index has fewer bits than the dimension needs, contrasting with an index that
// is wide enough, an array of one element, and an array whose size a parameter sets.

// breadth: reports | A two-bit index cannot reach all sixteen elements of the array.
// pair: index-covers-dimension
module narrow_index_read (
    input  logic [1:0] idx,
    output logic [7:0] y
);
  logic [7:0] mem [0:15];
  assign y = mem[idx];
endmodule

// breadth: clean | A four-bit index reaches all sixteen elements.
// pair: index-covers-dimension
module wide_enough_index_read (
    input  logic [3:0] idx,
    output logic [7:0] y
);
  logic [7:0] mem [0:15];
  assign y = mem[idx];
endmodule

// breadth: reports | An element written through a two-bit index of a sixteen-element array.
// pair: index-on-target
module narrow_index_write (
    input  logic [1:0] idx,
    input  logic [7:0] d
);
  logic [7:0] mem [0:15];
  always_comb mem[idx] = d;
endmodule

// breadth: clean | The same write through a four-bit index.
// pair: index-on-target
module wide_enough_index_write (
    input  logic [3:0] idx,
    input  logic [7:0] d
);
  logic [7:0] mem [0:15];
  always_comb mem[idx] = d;
endmodule

// breadth: reports | The array size comes from a parameter; the two-bit index is too narrow for it.
// pair: parameter-sized-dimension
module parameter_sized_narrow (
    input  logic [1:0] idx,
    output logic [7:0] y
);
  localparam int DEPTH = 16;
  logic [7:0] mem [0:DEPTH-1];
  assign y = mem[idx];
endmodule

// breadth: clean | The parameter gives four elements, which a two-bit index covers.
// pair: parameter-sized-dimension
module parameter_sized_covered (
    input  logic [1:0] idx,
    output logic [7:0] y
);
  localparam int DEPTH = 4;
  logic [7:0] mem [0:DEPTH-1];
  assign y = mem[idx];
endmodule

// breadth: reports | The array size comes from a parameter whose default a two-bit index covers; an instance that overrides it needs more bits.
// pair: instance-size-decides
module child #(parameter int DEPTH = 4)(input logic [1:0] idx, output logic [7:0] y);
  logic [7:0] mem [0:DEPTH-1];
  assign y = mem[idx];
endmodule
module top(input logic [1:0] idx, output logic [7:0] y);
  child #(.DEPTH(16)) u (.idx(idx), .y(y));
endmodule

// breadth: clean | The array size comes from a parameter whose default a two-bit index does not cover; the only instance overrides it with a size the index covers.
// pair: instance-size-decides
module child #(parameter int DEPTH = 16)(input logic [1:0] idx, output logic [7:0] y);
  logic [7:0] mem [0:DEPTH-1];
  assign y = mem[idx];
endmodule
module top(input logic [1:0] idx, output logic [7:0] y);
  child #(.DEPTH(4)) u (.idx(idx), .y(y));
endmodule

// breadth: reports | An element written in a concatenation whose other member has a width the declaration takes from `$bits`.
// pair: concatenated-target-member-width
module concat_member_width_from_bits (
    input  logic [1:0] idx,
    input  logic [7:0] d
);
  logic [7:0] mem [0:15];
  logic [$bits(d)-1:0] other;
  always_comb {mem[idx], other} = {d, d};
endmodule

// breadth: clean | The same concatenated write through a four-bit index.
// pair: concatenated-target-member-width
module concat_member_width_from_bits_wide_index (
    input  logic [3:0] idx,
    input  logic [7:0] d
);
  logic [7:0] mem [0:15];
  logic [$bits(d)-1:0] other;
  always_comb {mem[idx], other} = {d, d};
endmodule

// breadth: reports | An element written in a concatenation whose other member has a width that is the result of a function call.
// pair: concatenated-target-member-function-width
module concat_member_width_from_function (
    input  logic [1:0] idx,
    input  logic [7:0] d
);
  function automatic int width_of();
    return 8;
  endfunction
  logic [7:0] mem [0:15];
  logic [width_of()-1:0] other;
  always_comb {mem[idx], other} = {d, d};
endmodule

// breadth: clean | The same concatenated write through a four-bit index.
// pair: concatenated-target-member-function-width
module concat_member_width_from_function_wide_index (
    input  logic [3:0] idx,
    input  logic [7:0] d
);
  function automatic int width_of();
    return 8;
  endfunction
  logic [7:0] mem [0:15];
  logic [width_of()-1:0] other;
  always_comb {mem[idx], other} = {d, d};
endmodule

// breadth: reports | The element itself has a width taken from `$bits`, written in a concatenation.
// pair: concatenated-target-element-width
module concat_element_width_from_bits (
    input  logic [1:0] idx,
    input  logic [7:0] d
);
  logic [$bits(d)-1:0] mem [0:15];
  logic [3:0] other;
  always_comb {mem[idx], other} = {d, 4'b0};
endmodule

// breadth: clean | The same concatenated write through a four-bit index.
// pair: concatenated-target-element-width
module concat_element_width_from_bits_wide_index (
    input  logic [3:0] idx,
    input  logic [7:0] d
);
  logic [$bits(d)-1:0] mem [0:15];
  logic [3:0] other;
  always_comb {mem[idx], other} = {d, 4'b0};
endmodule
